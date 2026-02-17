import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import os
import shutil
import sys
import glob
import argparse
import subprocess
from datetime import datetime

def insert_sleep_gaps(df, max_gap_minutes=10):
    if df.empty: return df
    df = df.sort_values('Time').reset_index(drop=True)
    gaps = df['Time'].diff() > pd.Timedelta(minutes=max_gap_minutes)
    
    blank_rows = []
    for idx in df[gaps].index:
        blank_rows.append({
            'Time': df.loc[idx, 'Time'] - pd.Timedelta(seconds=1),
            'Value': None,
            'State': None
        })
        
    if blank_rows:
        df_blanks = pd.DataFrame(blank_rows)
        df = pd.concat([df, df_blanks], ignore_index=True).sort_values('Time')
    return df

def parse_upower_text(filepath):
    if not os.path.exists(filepath):
        return pd.DataFrame()
    try:
        df = pd.read_csv(filepath, sep=r'\s+', header=None, names=['Timestamp', 'Value', 'State'])
        df['Time'] = pd.to_datetime(df['Timestamp'], unit='s')
        df = df[(df['State'] != 'unknown') & (df['Value'] > 0.0)]
        df = df.sort_values("Time").drop_duplicates(subset=["Time"])
        df = insert_sleep_gaps(df)
        return df
    except Exception as e:
        print(f"Error reading {filepath}: {e}")
        return pd.DataFrame()

def get_upower_data(device_path):
    """Runs upower -i and returns a dict of key-value pairs."""
    try:
        result = subprocess.run(['upower', '-i', device_path], capture_output=True, text=True, check=True)
        data = {}
        for line in result.stdout.splitlines():
            parts = line.split(':', 1)
            if len(parts) == 2:
                key = parts[0].strip()
                value = parts[1].strip()
                data[key] = value
        return data
    except subprocess.CalledProcessError:
        print(f"Warning: Could not run upower on {device_path}")
        return {}
    except FileNotFoundError:
        print("Warning: upower command not found")
        return {}

def get_battery_health(upower_data):
    """Calculates battery health from energy-full and energy-full-design."""
    try:
        energy_full_str = upower_data.get('energy-full', '0 Wh').split()[0]
        energy_design_str = upower_data.get('energy-full-design', '0 Wh').split()[0]
        
        energy_full = float(energy_full_str)
        energy_design = float(energy_design_str)
        
        if energy_design > 0:
            health = (energy_full / energy_design) * 100
            return health
        return None
    except (ValueError, IndexError):
        return None

def check_prerequisites(base_path):
    """Checks if upower is installed and if the data directory exists."""
    if not shutil.which("upower"):
        print("Error: 'upower' is not installed or not in PATH.")
        print("Please install upower to use this tool.")
        sys.exit(1)
    
    if not os.path.exists(base_path):
        print(f"Error: Data directory '{base_path}' does not exist.")
        print("Please ensure upower is collecting data or specify the correct path.")
        sys.exit(1)

def detect_batteries(base_path):
    """
    Scans the base_path for battery history files and extracts device identifiers.
    Returns a list of unique device suffixes.
    """
    # Pattern to match: history-charge-*.dat
    # We use glob to find files matching this pattern
    search_pattern = os.path.join(base_path, "history-charge-*.dat")
    files = glob.glob(search_pattern)
    
    devices = set()
    for file_path in files:
        filename = os.path.basename(file_path)
        # Extract the suffix between 'history-charge-' and '.dat'
        # Filename format: history-charge-<suffix>.dat
        if filename.startswith("history-charge-") and filename.endswith(".dat"):
            suffix = filename[len("history-charge-"):-4]
            devices.add(suffix)
    
    return sorted(list(devices))

def select_device(devices):
    """
    Prompts the user to select a device from the list.
    """
    if not devices:
        print("No battery history files found.")
        sys.exit(1)
    
    if len(devices) == 1:
        print(f"Found one device: {devices[0]}")
        return devices[0]
    
    print("\nMultiple battery devices found:")
    for i, device in enumerate(devices):
        print(f"{i + 1}. {device}")
    
    while True:
        try:
            choice = input("\nSelect a device (enter the number): ")
            index = int(choice) - 1
            if 0 <= index < len(devices):
                return devices[index]
            else:
                print("Invalid selection. Please try again.")
        except ValueError:
            print("Invalid input. Please enter a number.")

def parse_arguments():
    parser = argparse.ArgumentParser(description="Generate a battery statistics dashboard.")
    parser.add_argument("--silent", action="store_true", help="Do not open the browser automatically.")
    parser.add_argument("--days", type=int, help="Limit data to the last N days.")
    parser.add_argument("--output-dir", type=str, default="/tmp", help="Directory to save the HTML report (default: /tmp).")
    parser.add_argument("--device", type=str, help="Specify the battery device name (suffix) to use.")
    return parser.parse_args()

def main():
    args = parse_arguments()

    base_path = "/var/lib/upower/"
    
    check_prerequisites(base_path)
    
    devices = detect_batteries(base_path)
    
    if args.device:
        if args.device in devices:
            device_suffix = args.device
        else:
            print(f"Error: Device '{args.device}' not found in history files.")
            print(f"Available devices: {', '.join(devices)}")
            sys.exit(1)
    else:
        # Interactive selection only if not silent, or if forced?
        # If silent is True, we probably shouldn't prompt.
        if args.silent:
            if not devices:
                print("No devices found.")
                sys.exit(1)
            # Pick first device automatically
            device_suffix = devices[0]
            if len(devices) > 1:
                print(f"Multiple devices found. --silent mode verified. Selecting first device: {device_suffix}")
        else:
            device_suffix = select_device(devices)
    
    print(f"\nGenerating percentile-scaled dashboard for {device_suffix}...")
    
    df_charge = parse_upower_text(os.path.join(base_path, f"history-charge-{device_suffix}.dat"))
    df_rate = parse_upower_text(os.path.join(base_path, f"history-rate-{device_suffix}.dat"))
    df_empty = parse_upower_text(os.path.join(base_path, f"history-time-empty-{device_suffix}.dat"))
    df_full = parse_upower_text(os.path.join(base_path, f"history-time-full-{device_suffix}.dat"))

    # Apply date filtering if requested
    if args.days:
        cutoff_date = pd.Timestamp.now() - pd.Timedelta(days=args.days)
        print(f"Filtering data strictly after {cutoff_date}")
        if not df_charge.empty: df_charge = df_charge[df_charge['Time'] >= cutoff_date]
        if not df_rate.empty: df_rate = df_rate[df_rate['Time'] >= cutoff_date]
        if not df_empty.empty: df_empty = df_empty[df_empty['Time'] >= cutoff_date]
        if not df_full.empty: df_full = df_full[df_full['Time'] >= cutoff_date]

    # Convert to hours and keep only active states (no hard ceilings!)
    if not df_empty.empty: 
        df_empty["Value"] = df_empty["Value"] / 3600
        df_empty = df_empty[df_empty['State'] == 'discharging']
        
    if not df_full.empty: 
        df_full["Value"] = df_full["Value"] / 3600
        df_full = df_full[df_full['State'] == 'charging']

    df_rate_clean = df_rate.dropna(subset=['Value'])
    df_rate_discharging = df_rate_clean[df_rate_clean['State'] == 'discharging']
    df_rate_charging = df_rate_clean[df_rate_clean['State'] == 'charging']

    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.08,
                        subplot_titles=("1. Battery Charge (%)", 
                                        "2. Power Transfer Rate (Watts)", 
                                        "3. Forecasted Time (Hours)"))

    if not df_charge.empty:
        fig.add_trace(go.Scatter(x=df_charge['Time'], y=df_charge['Value'], name="Charge %",
                                 line=dict(color="#00D4FF", width=3), connectgaps=False), row=1, col=1)

    if not df_rate_discharging.empty:
        fig.add_trace(go.Scatter(x=df_rate_discharging['Time'], y=df_rate_discharging['Value'], 
                                 mode='markers', name="Discharging (W)",
                                 marker=dict(color="#FF4B4B", size=4)), row=2, col=1)
        
    if not df_rate_charging.empty:
        fig.add_trace(go.Scatter(x=df_rate_charging['Time'], y=df_rate_charging['Value'], 
                                 mode='markers', name="Charging (W)",
                                 marker=dict(color="#00FF00", size=4)), row=2, col=1)

    if not df_empty.empty:
        fig.add_trace(go.Scatter(x=df_empty['Time'], y=df_empty['Value'], name="Time to Empty (h)",
                                 line=dict(color="#FFB000", width=2), connectgaps=False), row=3, col=1)
        
    if not df_full.empty:
        fig.add_trace(go.Scatter(x=df_full['Time'], y=df_full['Value'], name="Time to Full (h)",
                                 line=dict(color="#00FF00", width=2), connectgaps=False), row=3, col=1)

    # --- DYNAMIC Y-AXIS SCALING (The 98th Percentile Math) ---
    max_forecast_hours = 24  # Fallback default
    
    empty_98 = df_empty['Value'].quantile(0.98) if not df_empty.empty else 0
    full_98 = df_full['Value'].quantile(0.98) if not df_full.empty else 0
    calc_max = max(empty_98, full_98)
    
    if pd.notna(calc_max) and calc_max > 0:
        # We set the roof to 15% above the highest "normal" value for visual breathing room
        max_forecast_hours = calc_max * 1.15 
    # ---------------------------------------------------------

    # --- LIVE DATA & HEALTH CHECK ---
    # Construct device path (assuming standard UPower path structure)
    # The suffix usually matches what's used in /org/freedesktop/UPower/devices/battery_<suffix>
    # logic mostly works if suffix is BAT0. If suffix is 23-45... might be line-power.
    # Let's try to guess or use a standard path if unsure.
    # But usually devices list gives us e.g., 'BAT0'.
    
    # NOTE: user originally suggested upower -i /org/freedesktop/UPower/devices/battery_BAT0
    # The device suffix from file might be 'BAT0'.
    # If device_suffix is just a hex string or something else, we might need a mapping.
    # UPower history files often match the object path name.
    
    device_path = f"/org/freedesktop/UPower/devices/battery_{device_suffix}"
    # Fallback to just BAT0 if the suffix looks weird but user wants live data?
    # No, typically suffix matches.
    
    upower_data = get_upower_data(device_path)
    
    health = get_battery_health(upower_data)
    health_str = f"{health:.1f}%" if health else "Unknown"
    
    current_percentage = upower_data.get('percentage', 'N/A')
    current_state = upower_data.get('state', 'Unknown')
    current_watts = upower_data.get('energy-rate', '0 W')
    
    title_text = f"Battery Analysis: {device_suffix}"
    if health:
        title_text += f" | Battery Health: {health_str}"
        
    fig.update_layout(height=900, template="plotly_dark", 
                      title_text=title_text, 
                      hovermode="x unified",
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
    
    # Add Live Status Annotation
    status_annotation = f"<b>Live Status</b><br>State: {current_state}<br>Level: {current_percentage}<br>Rate: {current_watts}"
    
    fig.add_annotation(
        text=status_annotation,
        xref="paper", yref="paper",
        x=0.98, y=0.95,  # Top right corner
        showarrow=False,
        bgcolor="rgba(0,0,0,0.6)",
        bordercolor="#555",
        borderwidth=1,
        font=dict(size=12, color="white"),
        align="left"
    )
    
    fig.update_yaxes(rangemode="tozero")
    fig.update_yaxes(title_text="%", range=[0, 105], row=1, col=1)
    fig.update_yaxes(title_text="Watts", row=2, col=1)
    
    # Apply our smart percentiles to the 3rd graph!
    fig.update_yaxes(title_text="Hours", range=[0, max_forecast_hours], row=3, col=1)

    # Output directory handling
    output_dir = args.output_dir
    # If output_dir is default 'reports' and we're not running from source dir, 
    # we should maybe make it absolute or check permission.
    # But for now, let's respect the arg.
    
    if not os.path.exists(output_dir):
        try:
            os.makedirs(output_dir)
            print(f"Created output directory: {output_dir}")
        except OSError:
            # Fallback to /tmp if customized path fails or permission error
            output_dir = "/tmp"
            print(f"Warning: Could not create {args.output_dir}. Saving to /tmp instead.")

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    output_filename = f"Battery_Report_{device_suffix}_{timestamp}.html"
    output_path = os.path.join(output_dir, output_filename)
    
    fig.write_html(output_path)
    print(f"\nSuccess! Smart-scaled web dashboard generated at: {output_path}")
    
    # Try to open the file
    if not args.silent:
        try:
            if shutil.which("xdg-open"):
                subprocess.run(["xdg-open", output_path], check=False)
            else:
                print(f"Please open {output_path} in your browser.")
        except Exception as e:
            print(f"Could not open browser automatically: {e}")
    else:
        print("Silent mode: Browser not opened.")

if __name__ == "__main__":
    main()
