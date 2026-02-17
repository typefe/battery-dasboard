import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import os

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

def main():
    device_suffix = "ASUS_Battery-42"
    base_path = "/var/lib/upower/"
    
    print(f"Generating percentile-scaled dashboard for {device_suffix}...")
    
    df_charge = parse_upower_text(os.path.join(base_path, f"history-charge-{device_suffix}.dat"))
    df_rate = parse_upower_text(os.path.join(base_path, f"history-rate-{device_suffix}.dat"))
    df_empty = parse_upower_text(os.path.join(base_path, f"history-time-empty-{device_suffix}.dat"))
    df_full = parse_upower_text(os.path.join(base_path, f"history-time-full-{device_suffix}.dat"))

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

    fig.update_layout(height=900, template="plotly_dark", 
                      title_text="ASUS Hardware Battery Analysis", 
                      hovermode="x unified",
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
    
    fig.update_yaxes(rangemode="tozero")
    fig.update_yaxes(title_text="%", range=[0, 105], row=1, col=1)
    fig.update_yaxes(title_text="Watts", row=2, col=1)
    
    # Apply our smart percentiles to the 3rd graph!
    fig.update_yaxes(title_text="Hours", range=[0, max_forecast_hours], row=3, col=1)

    output_file = "battery_master_dashboard.html"
    fig.write_html(output_file)
    print(f"\nSuccess! Smart-scaled web dashboard generated at {output_file}")
    os.system(f"xdg-open {output_file}")

if __name__ == "__main__":
    main()
