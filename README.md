# Battery Stats Dashboard
![Battery Dashboard Preview](assets/preview.png)

A Python tool that generates a visual dashboard of your battery's health and usage history using `upower` data.

## Features

- **Auto-Detection**: Automatically finds battery history files in `/var/lib/upower/`.
- **Interactive Selection**: Prompts you to select a device if multiple are found.
- **Visual Analytics**: Generates interactive Plotly graphs for:
  - Battery Charge (%)
  - Power Transfer Rate (Watts)
  - Forecasted Time to Empty/Full
- **Smart Scaling**: Uses 98th percentile for y-axis scaling to handle outliers.
- **History Tracking**: Saves reports to a `reports/` folder with timestamps.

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

2.  Create a virtual environment (optional but recommended):
    ```bash
    python -m venv venv
    source venv/bin/activate
    ```

3.  Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```

## Usage

Run the script:

```bash
python battery_stats.py
```

Follow the on-screen prompts to select your battery device. The dashboard will automatically open in your default browser.

## Output

Reports are saved in the `reports/` directory with the format:
`Battery_Report_<Device_Name>_YYYY-MM-DD_HH-MM-SS.html`
