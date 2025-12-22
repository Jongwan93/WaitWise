# src/models.py

import os
import pickle

import numpy as np
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    roc_auc_score,
)
from sklearn.model_selection import RandomizedSearchCV, train_test_split
from sklearn.preprocessing import LabelEncoder

from src.features import load_and_prepare_features


def encode_categorical_features(df, categorical_cols, encoders=None, fit=True):
    """
    Encode categorical features using LabelEncoder.

    Args:
        df: DataFrame with categorical columns
        categorical_cols: List of categorical column names to encode
        encoders: Dictionary of existing encoders (for test/validation data)
        fit: If True, fit new encoders; if False, use provided encoders

    Returns:
        DataFrame with encoded columns, dictionary of encoders
    """
    df = df.copy()

    if encoders is None:
        encoders = {}

    for col in categorical_cols:
        if col not in df.columns:
            continue

        col_encoded = f"{col}_encoded"

        if fit:
            # Fit new encoder
            encoder = LabelEncoder()
            df[col_encoded] = encoder.fit_transform(df[col].astype(str))
            encoders[col] = encoder
        else:
            # Use existing encoder
            if col in encoders:
                # Handle unseen categories by mapping them to 'Unknown'
                df[col] = df[col].astype(str)
                encoder = encoders[col]
                known_classes = set(encoder.classes_)
                # Replace unknown values with a value that exists in the encoder
                # Use the first class as default if "Unknown" doesn't exist
                default_value = (
                    "Unknown" if "Unknown" in known_classes else encoder.classes_[0]
                )
                df.loc[~df[col].isin(known_classes), col] = default_value
                df[col_encoded] = encoder.transform(df[col])
            else:
                # If encoder doesn't exist, skip this column
                continue

    return df, encoders


def prepare_features_for_modeling(df, encoders=None, fit=True):
    """
    Prepare features for modeling by encoding categoricals and selecting features.

    Args:
        df: DataFrame with all features
        encoders: Dictionary of existing encoders (for test data)
        fit: If True, fit new encoders; if False, use provided encoders

    Returns:
        X: Feature matrix, y_class: classification target, y_reg: regression target,
           feature_names, encoders
    """
    df = df.copy()

    # Categorical columns to encode
    categorical_cols = ["Line", "Station", "Bound", "Code", "time_of_day"]

    # Encode categorical features
    df, encoders = encode_categorical_features(df, categorical_cols, encoders, fit=fit)

    # Create interaction features (after encoding)
    if "hour" in df.columns and "day_of_week" in df.columns:
        df["hour_x_day_of_week"] = df["hour"] * df["day_of_week"]

    if "is_rush_hour" in df.columns and "is_weekend" in df.columns:
        df["rush_hour_x_weekend"] = df["is_rush_hour"] * (1 - df["is_weekend"])

    if "Station_encoded" in df.columns and "Line_encoded" in df.columns:
        df["station_x_line"] = df["Station_encoded"] * df["Line_encoded"]

    # Select feature columns
    feature_cols = [
        # Time features
        "year",
        "month",
        "day",
        "day_of_week",
        "day_of_year",
        "week",
        "quarter",
        "season",
        "is_weekend",
        "hour",
        "is_rush_hour",
        # Cyclical encoding features
        "hour_sin",
        "hour_cos",
        "day_of_week_sin",
        "day_of_week_cos",
        "month_sin",
        "month_cos",
        # Interaction features
        "hour_x_day_of_week",
        "rush_hour_x_weekend",
        "station_x_line",
        # Weather features (if available)
        "Max Temp (°C)",
        "Min Temp (°C)",
        "Mean Temp (°C)",
        "Total Rain (mm)",
        "Total Snow (cm)",
        "Total Precip (mm)",
        "Snow on Grnd (cm)",
        "Spd of Max Gust (km/h)",
        # Encoded categorical features
        "Line_encoded",
        "Station_encoded",
        "Bound_encoded",
        "Code_encoded",
        "time_of_day_encoded",
    ]

    # Keep only columns that exist in the dataframe
    available_features = [col for col in feature_cols if col in df.columns]
    X = df[available_features].copy()

    # Handle missing values (fill with median for numeric, mode for categorical)
    for col in X.columns:
        if X[col].dtype in ["int64", "float64"]:
            X[col] = X[col].fillna(X[col].median())
        else:
            X[col] = X[col].fillna(X[col].mode()[0] if not X[col].mode().empty else 0)

    # Targets
    y_class = df["delay_flag"]  # Classification target
    y_reg = df["Min Delay"]  # Regression target

    return X, y_class, y_reg, available_features, encoders


def train_classification_model(
    X_train, y_train, X_test, y_test, tune_hyperparams=True, n_iter=30
):
    """
    Train a Random Forest classifier to predict delay occurrence.

    Args:
        X_train: Training features
        y_train: Training labels (delay_flag)
        X_test: Test features
        y_test: Test labels
        tune_hyperparams: Whether to use hyperparameter tuning
        n_iter: Number of parameter settings sampled for RandomizedSearchCV

    Returns:
        Trained model, predictions, metrics dictionary
    """
    print("\n" + "=" * 60)
    print("Training Classification Model (Delay Prediction)")
    print("=" * 60)

    if tune_hyperparams:
        print("  Using RandomizedSearchCV for hyperparameter tuning...")
        # Parameter distribution for hyperparameter tuning
        param_dist = {
            "n_estimators": [100, 200, 300, 500],
            "max_depth": [10, 15, 20, 25, None],
            "min_samples_split": [2, 5, 10, 20],
            "min_samples_leaf": [1, 2, 4, 8],
            "max_features": ["sqrt", "log2", None],
            "bootstrap": [True, False],
        }

        base_model = RandomForestClassifier(random_state=42, n_jobs=-1)
        search = RandomizedSearchCV(
            base_model,
            param_dist,
            n_iter=n_iter,
            cv=3,  # 3-fold CV for faster tuning
            scoring="roc_auc",
            n_jobs=-1,
            random_state=42,
            verbose=1,
        )

        print(f"  Searching {n_iter} parameter combinations...")
        search.fit(X_train, y_train)
        model = search.best_estimator_
        print(f"\n  ✓ Best parameters: {search.best_params_}")
        print(f"  ✓ Best CV score (AUC): {search.best_score_:.4f}")
    else:
        # Use default parameters
        model = RandomForestClassifier(
            n_estimators=100,
            max_depth=20,
            min_samples_split=10,
            min_samples_leaf=4,
            random_state=42,
            n_jobs=-1,
        )
        print(f"Training on {len(X_train)} samples with default parameters...")
        model.fit(X_train, y_train)

    # Predictions
    y_train_pred = model.predict(X_train)
    y_test_pred = model.predict(X_test)
    y_test_proba = model.predict_proba(X_test)[:, 1]  # Probability of delay

    # Metrics
    train_acc = accuracy_score(y_train, y_train_pred)
    test_acc = accuracy_score(y_test, y_test_pred)

    # Handle case where test set might have only one class
    try:
        test_auc = roc_auc_score(y_test, y_test_proba)
    except ValueError:
        test_auc = None
        print("  Warning: Could not calculate AUC (only one class in test set)")

    metrics = {
        "train_accuracy": train_acc,
        "test_accuracy": test_acc,
        "test_auc": test_auc,
        "classification_report": classification_report(y_test, y_test_pred),
        "confusion_matrix": confusion_matrix(y_test, y_test_pred),
    }

    print("\n✓ Classification Model Training Complete")
    print(f"  Train Accuracy: {train_acc:.4f}")
    print(f"  Test Accuracy: {test_acc:.4f}")
    if test_auc is not None:
        print(f"  Test AUC: {test_auc:.4f}")

    print("\n  Classification Report:")
    print(metrics["classification_report"])

    return model, y_test_pred, metrics


def train_regression_model(
    X_train,
    y_train,
    X_test,
    y_test,
    use_log_transform=True,
    tune_hyperparams=True,
    n_iter=30,
):
    """
    Train a Random Forest regressor to predict delay duration.
    Note: This should be trained only on delayed cases.

    Args:
        X_train: Training features (only delayed cases)
        y_train: Training targets (Min Delay values)
        X_test: Test features (only delayed cases)
        y_test: Test targets
        use_log_transform: Whether to use log-transform for delay (helps with right-skewed data)
        tune_hyperparams: Whether to use hyperparameter tuning
        n_iter: Number of parameter settings sampled for RandomizedSearchCV

    Returns:
        Trained model, predictions, metrics dictionary
    """
    print("\n" + "=" * 60)
    print("Training Regression Model (Delay Duration Prediction)")
    print("=" * 60)

    # Apply log-transform if requested (log(1 + delay) handles zeros and reduces right skew)
    if use_log_transform:
        print("  Using log-transform for delay durations...")
        y_train_log = np.log1p(y_train)  # log(1 + delay)
        y_test_log = np.log1p(y_test)
    else:
        y_train_log = y_train
        y_test_log = y_test

    if tune_hyperparams:
        print("  Using RandomizedSearchCV for hyperparameter tuning...")
        # Parameter distribution optimized for regression
        param_dist = {
            "n_estimators": [100, 200, 300, 500],
            "max_depth": [10, 15, 20, 25, None],
            "min_samples_split": [5, 10, 20, 30],
            "min_samples_leaf": [2, 4, 8, 12],
            "max_features": ["sqrt", "log2", 0.8, None],
            "bootstrap": [True, False],
        }

        base_model = RandomForestRegressor(random_state=42, n_jobs=-1)
        search = RandomizedSearchCV(
            base_model,
            param_dist,
            n_iter=n_iter,
            cv=3,  # 3-fold CV
            scoring="r2",
            n_jobs=-1,
            random_state=42,
            verbose=1,
        )

        print(f"  Searching {n_iter} parameter combinations...")
        search.fit(X_train, y_train_log)
        model = search.best_estimator_
        print(f"\n  ✓ Best parameters: {search.best_params_}")
        print(f"  ✓ Best CV score (R²): {search.best_score_:.4f}")
    else:
        # Use default parameters with better regularization
        model = RandomForestRegressor(
            n_estimators=200,
            max_depth=15,
            min_samples_split=20,
            min_samples_leaf=8,
            max_features=0.8,
            random_state=42,
            n_jobs=-1,
        )
        print(f"Training on {len(X_train)} delayed cases with default parameters...")
        model.fit(X_train, y_train_log)

    # Predictions (in log space)
    y_train_pred_log = model.predict(X_train)
    y_test_pred_log = model.predict(X_test)

    # Convert back to original scale if log-transform was used
    if use_log_transform:
        y_train_pred = np.expm1(y_train_pred_log)  # exp(pred) - 1
        y_test_pred = np.expm1(y_test_pred_log)
        print("  ✓ Predictions converted back from log scale")
    else:
        y_train_pred = y_train_pred_log
        y_test_pred = y_test_pred_log

    # Metrics (on original scale)
    train_mae = mean_absolute_error(y_train, y_train_pred)
    test_mae = mean_absolute_error(y_test, y_test_pred)
    # Calculate RMSE manually (sqrt of MSE) for compatibility
    train_rmse = np.sqrt(mean_squared_error(y_train, y_train_pred))
    test_rmse = np.sqrt(mean_squared_error(y_test, y_test_pred))
    train_r2 = r2_score(y_train, y_train_pred)
    test_r2 = r2_score(y_test, y_test_pred)

    metrics = {
        "train_mae": train_mae,
        "test_mae": test_mae,
        "train_rmse": train_rmse,
        "test_rmse": test_rmse,
        "train_r2": train_r2,
        "test_r2": test_r2,
        "use_log_transform": use_log_transform,
    }

    print("\n✓ Regression Model Training Complete")
    print(f"  Train MAE: {train_mae:.2f} minutes")
    print(f"  Test MAE: {test_mae:.2f} minutes")
    print(f"  Train RMSE: {train_rmse:.2f} minutes")
    print(f"  Test RMSE: {test_rmse:.2f} minutes")
    print(f"  Train R²: {train_r2:.4f}")
    print(f"  Test R²: {test_r2:.4f}")
    if use_log_transform:
        print("  (Trained with log-transform)")

    # Store log-transform flag in model for prediction
    model.use_log_transform = use_log_transform

    return model, y_test_pred, metrics


def train_models(
    delay_data_path="data/clean_data/final_ttc_data.csv",
    climate_data_path="./data",
    years=None,
    test_size=0.2,
    random_state=42,
    save_models=True,
    model_dir="models",
    tune_hyperparams=True,
    regression_log_transform=True,
    n_iter=30,
):
    """
    Main function to train both classification and regression models.

    Args:
        delay_data_path: Path to cleaned delay data
        climate_data_path: Path to data directory with climate files
        years: List of years to use for training
        test_size: Proportion of data to use for testing
        random_state: Random seed for reproducibility
        save_models: Whether to save trained models
        model_dir: Directory to save models

    Returns:
        Dictionary containing models, encoders, metrics, and feature names
    """
    if years is None:
        years = ["2018", "2019", "2020", "2021", "2022"]

    print("=" * 60)
    print("MODEL TRAINING PIPELINE")
    print("=" * 60)

    # Load and prepare features
    print("\nStep 1: Loading and preparing features...")
    df = load_and_prepare_features(delay_data_path, climate_data_path, years=years)

    if df.empty:
        raise ValueError("No data loaded. Please check your data paths.")

    print(f"  Loaded {len(df)} records")

    # Prepare features for modeling
    print("\nStep 2: Encoding categorical features and preparing feature matrix...")
    X, y_class, y_reg, feature_names, encoders = prepare_features_for_modeling(
        df, fit=True
    )
    print(f"  Prepared {len(feature_names)} features")
    print(f"  Features: {feature_names[:10]}...")  # Show first 10

    # Split data for classification
    print(f"\nStep 3: Splitting data (test_size={test_size})...")
    X_train, X_test, y_class_train, y_class_test = train_test_split(
        X, y_class, test_size=test_size, random_state=random_state, stratify=y_class
    )
    print(f"  Train set: {len(X_train)} samples")
    print(f"  Test set: {len(X_test)} samples")
    print(f"  Train delay rate: {y_class_train.mean():.2%}")
    print(f"  Test delay rate: {y_class_test.mean():.2%}")

    # Train classification model
    clf_model, clf_pred, clf_metrics = train_classification_model(
        X_train,
        y_class_train,
        X_test,
        y_class_test,
        tune_hyperparams=tune_hyperparams,
        n_iter=n_iter,
    )

    # Prepare regression data (only delayed cases)
    print("\nStep 4: Preparing regression data (delayed cases only)...")
    train_delayed = y_class_train == 1
    test_delayed = y_class_test == 1

    X_train_reg = X_train[train_delayed]
    y_train_reg = y_reg.iloc[X_train.index[train_delayed]]
    X_test_reg = X_test[test_delayed]
    y_test_reg = y_reg.iloc[X_test.index[test_delayed]]

    print(f"  Train delayed cases: {len(X_train_reg)}")
    print(f"  Test delayed cases: {len(X_test_reg)}")

    if len(X_train_reg) == 0:
        print(
            "  ⚠ Warning: No delayed cases in training set. Skipping regression model."
        )
        reg_model = None
        reg_metrics = None
    else:
        # Train regression model
        reg_model, reg_pred, reg_metrics = train_regression_model(
            X_train_reg,
            y_train_reg,
            X_test_reg,
            y_test_reg,
            use_log_transform=regression_log_transform,
            tune_hyperparams=tune_hyperparams,
            n_iter=n_iter,
        )

    # Save models if requested
    if save_models:
        print(f"\nStep 5: Saving models to '{model_dir}'...")
        os.makedirs(model_dir, exist_ok=True)

        # Save classification model
        clf_path = os.path.join(model_dir, "classification_model.pkl")
        with open(clf_path, "wb") as f:
            pickle.dump(clf_model, f)
        print(f"  ✓ Saved: {clf_path}")

        # Save regression model
        if reg_model is not None:
            reg_path = os.path.join(model_dir, "regression_model.pkl")
            with open(reg_path, "wb") as f:
                pickle.dump(reg_model, f)
            print(f"  ✓ Saved: {reg_path}")

        # Save encoders
        encoders_path = os.path.join(model_dir, "encoders.pkl")
        with open(encoders_path, "wb") as f:
            pickle.dump(encoders, f)
        print(f"  ✓ Saved: {encoders_path}")

        # Save feature names
        features_path = os.path.join(model_dir, "feature_names.pkl")
        with open(features_path, "wb") as f:
            pickle.dump(feature_names, f)
        print(f"  ✓ Saved: {features_path}")

    print("\n" + "=" * 60)
    print("TRAINING COMPLETE")
    print("=" * 60)

    return {
        "classification_model": clf_model,
        "regression_model": reg_model,
        "encoders": encoders,
        "feature_names": feature_names,
        "classification_metrics": clf_metrics,
        "regression_metrics": reg_metrics,
    }


if __name__ == "__main__":
    # Train models with default settings
    results = train_models()
    print("\n✓ Model training pipeline completed successfully!")
