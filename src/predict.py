# src/predict.py

import os
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

from src.features import create_time_features


def load_models(model_dir="models"):
    """
    Load trained models, encoders, and feature names.

    Args:
        model_dir: Directory containing saved models

    Returns:
        Dictionary with models, encoders, and feature_names
    """
    if not os.path.isabs(model_dir):
        script_dir = Path(__file__).parent.parent
        model_dir = os.path.join(script_dir, model_dir)

    with open(os.path.join(model_dir, "classification_model.pkl"), "rb") as f:
        classification_model = pickle.load(f)

    with open(os.path.join(model_dir, "regression_model.pkl"), "rb") as f:
        regression_model = pickle.load(f)

    with open(os.path.join(model_dir, "encoders.pkl"), "rb") as f:
        encoders = pickle.load(f)

    with open(os.path.join(model_dir, "feature_names.pkl"), "rb") as f:
        feature_names = pickle.load(f)

    return {
        "classification_model": classification_model,
        "regression_model": regression_model,
        "encoders": encoders,
        "feature_names": feature_names,
    }


def prepare_prediction_features(
    date,
    time,
    line,
    station,
    bound="Unknown",
    code="Unknown",
    climate_data=None,
    encoders=None,
    feature_names=None,
):
    """
    Prepare features for prediction from input data.

    Args:
        date: Date string (YYYY-MM-DD) or datetime object
        time: Time string (HH:MM) or hour (int)
        line: Subway line (e.g., "YU", "BD", "SRT")
        station: Station name
        bound: Direction/Bound (default: "Unknown")
        code: Delay code (default: "Unknown")
        climate_data: DataFrame with climate data for the date (optional)
        encoders: Dictionary of label encoders (from trained models)
        feature_names: List of feature names expected by the model

    Returns:
        Feature array ready for model prediction
    """
    # Convert date to datetime if string
    if isinstance(date, str):
        date = pd.to_datetime(date)
    elif not isinstance(date, pd.Timestamp):
        date = pd.to_datetime(date)

    # Handle time input - preserve minutes for accurate rush hour calculation
    if isinstance(time, str):
        # Parse time string (HH:MM) and preserve it
        time_parsed = pd.to_datetime(time, format="%H:%M")
        hour = time_parsed.hour
        minute = time_parsed.minute
        time_str = f"{hour:02d}:{minute:02d}"
    elif isinstance(time, (int, float)):
        hour = int(time)
        minute = 0
        time_str = f"{hour:02d}:00"
    else:
        hour = 0
        minute = 0
        time_str = "00:00"

    # Create base DataFrame
    df = pd.DataFrame(
        {
            "Date": [date],
            "Time": [time_str],  # Use full time string with minutes
            "Line": [line],
            "Station": [station],
            "Bound": [bound],
            "Code": [code],
        }
    )

    # Merge climate data if provided
    if climate_data is not None:
        # Climate data should already be cleaned, but ensure it has Date column
        if "Date" not in climate_data.columns and "Date/Time" in climate_data.columns:
            climate_data = climate_data.copy()
            climate_data["Date"] = pd.to_datetime(climate_data["Date/Time"])
        df = df.merge(climate_data, on="Date", how="left")

    # Create time features
    df = create_time_features(df)

    # Encode categorical features using trained encoders
    from src.models import encode_categorical_features

    categorical_cols = ["Line", "Station", "Bound", "Code", "time_of_day"]
    df, _ = encode_categorical_features(df, categorical_cols, encoders, fit=False)

    # Create interaction features (same as in prepare_features_for_modeling)
    if "hour" in df.columns and "day_of_week" in df.columns:
        df["hour_x_day_of_week"] = df["hour"] * df["day_of_week"]

    if "is_rush_hour" in df.columns and "is_weekend" in df.columns:
        df["rush_hour_x_weekend"] = df["is_rush_hour"] * (1 - df["is_weekend"])

    if "Station_encoded" in df.columns and "Line_encoded" in df.columns:
        df["station_x_line"] = df["Station_encoded"] * df["Line_encoded"]

    # Select features matching model's expected features
    available_features = [f for f in feature_names if f in df.columns]
    X = df[available_features].copy()

    # Ensure all required features are present (fill missing with defaults)
    for feat in feature_names:
        if feat not in X.columns:
            # Use default values for missing features
            if "encoded" in feat:
                X[feat] = 0
            elif feat in [
                "Max Temp (°C)",
                "Min Temp (°C)",
                "Mean Temp (°C)",
                "Total Rain (mm)",
                "Total Snow (cm)",
                "Total Precip (mm)",
                "Snow on Grnd (cm)",
                "Spd of Max Gust (km/h)",
            ]:
                X[feat] = 0.0  # Default weather values
            else:
                X[feat] = 0

    # Reorder columns to match feature_names
    X = X[feature_names]

    # Fill any remaining NaN values
    X = X.fillna(0)

    return X  # Return as DataFrame to preserve feature names


def predict_delay(
    date,
    time,
    line,
    station,
    bound="Unknown",
    code="Unknown",
    climate_data=None,
    model_dir="models",
):
    """
    Predict if a delay will occur and its duration.

    Args:
        date: Date string (YYYY-MM-DD) or datetime object
        time: Time string (HH:MM) or hour (int 0-23)
        line: Subway line (e.g., "YU", "BD", "SRT")
        station: Station name
        bound: Direction/Bound (default: "Unknown")
        code: Delay code (default: "Unknown")
        climate_data: DataFrame with climate data for the date (optional)
        model_dir: Directory containing trained models

    Returns:
        Dictionary with predictions:
        - will_delay: bool, whether delay is predicted
        - delay_probability: float, probability of delay (0-1)
        - delay_duration: float, predicted delay in minutes (if will_delay=True, else 0)
    """
    # Load models
    models = load_models(model_dir)

    # Prepare features
    features = prepare_prediction_features(
        date=date,
        time=time,
        line=line,
        station=station,
        bound=bound,
        code=code,
        climate_data=climate_data,
        encoders=models["encoders"],
        feature_names=models["feature_names"],
    )

    # Ensure features is a DataFrame (single row)
    if isinstance(features, pd.DataFrame):
        features_df = features
    else:
        # Convert numpy array to DataFrame with feature names
        features_df = pd.DataFrame(
            features.reshape(1, -1), columns=models["feature_names"]
        )

    # Classification prediction (will there be a delay?)
    delay_probability = models["classification_model"].predict_proba(features_df)[0, 1]
    will_delay = models["classification_model"].predict(features_df)[0] == 1

    # Regression prediction (delay duration, only if delay predicted)
    delay_duration = 0.0
    if will_delay:
        delay_duration_pred = models["regression_model"].predict(features_df)[0]
        # Convert back from log space if model was trained with log-transform
        # Check if model has use_log_transform attribute (new models) or use default False (old models)
        use_log_transform = getattr(
            models["regression_model"], "use_log_transform", False
        )
        if use_log_transform:
            delay_duration = np.expm1(delay_duration_pred)  # exp(pred) - 1
        else:
            delay_duration = delay_duration_pred
        delay_duration = max(0, delay_duration)  # Ensure non-negative

    return {
        "will_delay": bool(will_delay),
        "delay_probability": float(delay_probability),
        "delay_duration": float(delay_duration),
    }


def predict_from_dataframe(df, climate_data=None, model_dir="models"):
    """
    Make predictions for multiple rows in a DataFrame.

    Args:
        df: DataFrame with columns: Date, Time, Line, Station, Bound (optional), Code (optional)
        climate_data: DataFrame with climate data (will be merged by Date)
        model_dir: Directory containing trained models

    Returns:
        DataFrame with added prediction columns: will_delay, delay_probability, delay_duration
    """
    # Load models once
    models = load_models(model_dir)

    results = []
    for _, row in df.iterrows():
        # Get climate data for this date if available
        row_climate = None
        if climate_data is not None:
            row_climate = climate_data[climate_data["Date"] == row["Date"]]

        pred = predict_delay(
            date=row["Date"],
            time=row["Time"],
            line=row["Line"],
            station=row["Station"],
            bound=row.get("Bound", "Unknown"),
            code=row.get("Code", "Unknown"),
            climate_data=row_climate,
            model_dir=model_dir,
        )
        results.append(pred)

    # Add predictions to dataframe
    df = df.copy()
    df["will_delay"] = [r["will_delay"] for r in results]
    df["delay_probability"] = [r["delay_probability"] for r in results]
    df["delay_duration"] = [r["delay_duration"] for r in results]

    return df
