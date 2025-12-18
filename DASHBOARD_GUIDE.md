# WaitWise Dashboard Guide

## Quick Start

### 1. Make sure models are trained
```bash
python scripts/train_models.py
```

### 2. Launch the dashboard
```bash
streamlit run app.py
```

The dashboard will automatically open in your browser at `http://localhost:8501`

## Dashboard Features

### 🔮 Delay Prediction Page
- Select date, time, line, and station
- Get instant predictions about delays
- See delay probability and expected duration
- Optional weather data integration

### 📊 Delay Insights Page
- View historical delay statistics
- Analyze temporal patterns (hour, day, month)
- Interactive charts and visualizations

### 🚉 Station Analysis Page
- Search by station name
- View station-specific statistics
- Breakdown by subway line

### ℹ️ About Page
- Project information
- How it works
- Technical details

## Tips

- Use weather data for better accuracy (toggle on prediction page)
- Check Delay Insights to understand patterns
- Station Analysis helps identify problematic stations

## Troubleshooting

**Models not found error:**
- Run `python scripts/train_models.py` first

**Climate data not loading:**
- Ensure climate CSV files are in `data/raw_data/`
- Check file naming: `en_climate_daily_ON_6158355_YYYY_P1D.csv`

**Dashboard not starting:**
- Make sure streamlit is installed: `pip install streamlit`
- Check if port 8501 is available
