# WaitWise - TTC Delay Predictor

A data-centric application designed to analyze and predict subway service disruptions within the Toronto Transit Commission (TTC) network.

## Project Overview

WaitWise helps Toronto commuters estimate potential delays and optimize their travel routes using machine learning models trained on historical TTC delay data (2018-2022) combined with weather data.

## Features

- 🔮 **Delay Prediction**: Predict if a subway line will be delayed
- ⏱️ **Duration Estimation**: Estimate delay duration when delays occur
- 🌤️ **Weather Integration**: Uses historical weather data for better predictions
- 📊 **Data Insights**: Analyze delay patterns and station-specific bottlenecks
- 🎨 **Interactive Dashboard**: User-friendly web interface for predictions

## Project Structure

```
WaitWise/
├── app.py                    # Streamlit dashboard application
├── data/
│   ├── raw_data/            # Raw TTC and climate data files
│   └── clean_data/          # Processed data
├── models/                   # Trained ML models
├── evaluation/               # Model evaluation and EDA results
├── scripts/                  # Executable scripts
│   ├── preprocess_data.py   # Data preprocessing
│   ├── train_models.py      # Model training
│   ├── predict.py           # Command-line prediction
│   ├── evaluate_models.py   # Model evaluation
│   └── run_eda.py           # Exploratory Data Analysis
├── src/                      # Source code modules
│   ├── preprocess.py        # Data loading and cleaning
│   ├── features.py          # Feature engineering
│   ├── models.py            # Model training functions
│   ├── predict.py           # Prediction functions
│   ├── evaluate.py          # Model evaluation
│   └── eda.py               # EDA analysis
└── tests/                    # Test files
```

## Installation

1. **Clone the repository** (if applicable)

2. **Create a virtual environment**:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. **Install dependencies**:
```bash
pip install -r requirements.txt
```

## Usage

### 1. Preprocess Data

Clean and prepare the data:
```bash
python scripts/preprocess_data.py
```

### 2. Train Models

Train classification and regression models:
```bash
python scripts/train_models.py
```

This will:
- Load and merge delay and climate data
- Create features
- Train classification model (delay/no delay)
- Train regression model (delay duration)
- Save models to `models/` directory

### 3. Run Dashboard

Launch the interactive dashboard:
```bash
streamlit run app.py
```

The dashboard will open in your browser at `http://localhost:8501`

### 4. Make Predictions (Command Line)

```bash
python scripts/predict.py \
  --date 2022-03-15 \
  --time 08:30 \
  --line YU \
  --station "BLOOR STATION" \
  --use-climate
```

Results will be saved in `evaluation/eda/` directory.

### 5. Run Tests

```bash
pytest tests/ -v
```

## Model Performance

### Classification Model
- **Accuracy**: 79.30%
- **AUC**: 0.879
- **Precision**: 73.12%
- **Recall**: 83.33%

### Regression Model
- **MAE**: 5.06 minutes
- **RMSE**: 17.77 minutes
- **R²**: 0.20

## Key Features Used

- Time features: hour, day of week, month, season, is_weekend
- Weather features: temperature, precipitation, snow, wind
- Location features: line, station, bound, code
- Historical patterns

## Data Sources

- **TTC Subway Delay Data**: Official TTC datasets (2018-2025)
- **Climate Data**: Environment Canada daily climate data for Toronto

## Technologies Used

- Python 3.13
- pandas, numpy - Data processing
- scikit-learn - Machine learning
- matplotlib, seaborn - Visualization
- streamlit - Dashboard interface
- pytest - Testing

## License

This project uses public data from TTC and Environment Canada.

## Contributing

This is a personal project. Suggestions and feedback are welcome!

