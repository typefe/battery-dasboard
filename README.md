# Battery Stats Dashboard
![Battery Dashboard Preview](assets/preview.png)

A Python tool that generates a visual dashboard of your battery's health and usage history using `upower` data.

## Features

- **Battery Health Calculation**: Displays your battery's health percentage based on energy-full vs. energy-full-design.
- **Live Status Annotation**: dynamic overlay showing real-time percentage, state, and wattage.
- **Auto-Detection**: Automatically finds battery history files in `/var/lib/upower/`.
- **Interactive Selection**: Prompts you to select a device if multiple are found.
- **Visual Analytics**: Generates interactive Plotly graphs for:
  - Battery Charge (%)
  - Power Transfer Rate (Watts)
  - Forecasted Time to Empty/Full
- **Smart Scaling**: Uses 98th percentile for y-axis scaling to handle outliers.
- **History Tracking**: Saves reports to `/tmp` (default) or a custom directory with timestamps.

## Prerequisites

- **Linux** (tested on Arch Linux)
- **upower** service running and collecting data.
- Python 3.x

## Installation

1.  Clone the repository:
    ```bash
    git clone https://github.com/yourusername/battery-stats.git
    cd battery-stats
    ```

2.  Install the package:
    ```bash
    pip install .
    ```

## Usage

After installation, you can run the dashboard from anywhere:

```bash
battery-dashboard
```

### Command Line Arguments

You can customize the behavior using flags:

- **`--silent`**: Generates the report without opening the browser automatically. Great for background tasks.
- **`--days N`**: Limits the data analysis to the last N days.
- **`--output-dir DIR`**: Specifies the directory to save the HTML report (default is `/tmp`).
- **`--device NAME`**: Selects a specific battery device by its suffix (e.g., `BAT0`) to bypass interactive selection.

### Examples

**Run silently and save to a specific folder:**
```bash
battery-dashboard --silent --output-dir ~/Documents/battery-reports
```

**Analyze only the last 7 days:**
```bash
battery-dashboard --days 7
```

**Run for a specific device in a cron job:**
```bash
battery-dashboard --silent --device BAT0
```

## Output

Reports are saved with the format:
`Battery_Report_<Device_Name>_YYYY-MM-DD_HH-MM-SS.html`
