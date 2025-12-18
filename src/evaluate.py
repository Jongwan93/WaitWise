# src/evaluate.py

"""
Model evaluation and analysis functions.
"""

import os
import pickle
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.metrics import (
    auc,
    confusion_matrix,
    roc_curve,
)

from src.features import load_and_prepare_features


def load_saved_models(model_dir="models"):
    """Load saved models and metadata."""
    if not os.path.isabs(model_dir):
        script_dir = Path(__file__).parent.parent
        model_dir = os.path.join(script_dir, model_dir)

    with open(os.path.join(model_dir, "classification_model.pkl"), "rb") as f:
        clf_model = pickle.load(f)

    with open(os.path.join(model_dir, "regression_model.pkl"), "rb") as f:
        reg_model = pickle.load(f)

    with open(os.path.join(model_dir, "encoders.pkl"), "rb") as f:
        encoders = pickle.load(f)

    with open(os.path.join(model_dir, "feature_names.pkl"), "rb") as f:
        feature_names = pickle.load(f)

    return {
        "classification_model": clf_model,
        "regression_model": reg_model,
        "encoders": encoders,
        "feature_names": feature_names,
    }


def get_feature_importance(models, feature_names, top_n=20):
    """
    Get feature importance from trained models.

    Args:
        models: Dictionary containing trained models
        feature_names: List of feature names
        top_n: Number of top features to return

    Returns:
        DataFrame with feature importance
    """
    # Classification model feature importance
    clf_importance = models["classification_model"].feature_importances_
    clf_df = pd.DataFrame(
        {"feature": feature_names, "importance": clf_importance}
    ).sort_values("importance", ascending=False)

    # Regression model feature importance
    reg_importance = models["regression_model"].feature_importances_
    reg_df = pd.DataFrame(
        {"feature": feature_names, "importance": reg_importance}
    ).sort_values("importance", ascending=False)

    return {
        "classification": clf_df.head(top_n),
        "regression": reg_df.head(top_n),
    }


def plot_feature_importance(importance_df, title, save_path=None):
    """
    Plot feature importance.

    Args:
        importance_df: DataFrame with feature and importance columns
        title: Plot title
        save_path: Path to save the plot (optional)
    """
    plt.figure(figsize=(10, 8))
    plt.barh(range(len(importance_df)), importance_df["importance"].values)
    plt.yticks(range(len(importance_df)), importance_df["feature"].values)
    plt.xlabel("Feature Importance")
    plt.title(title)
    plt.gca().invert_yaxis()
    plt.tight_layout()

    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches="tight")
        print(f"  Saved: {save_path}")

    plt.close()


def plot_confusion_matrix(y_true, y_pred, save_path=None):
    """
    Plot confusion matrix.

    Args:
        y_true: True labels
        y_pred: Predicted labels
        save_path: Path to save the plot (optional)
    """
    cm = confusion_matrix(y_true, y_pred)
    plt.figure(figsize=(8, 6))
    sns.heatmap(
        cm,
        annot=True,
        fmt="d",
        cmap="Blues",
        xticklabels=["No Delay", "Delay"],
        yticklabels=["No Delay", "Delay"],
    )
    plt.ylabel("True Label")
    plt.xlabel("Predicted Label")
    plt.title("Confusion Matrix - Delay Classification")
    plt.tight_layout()

    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches="tight")
        print(f"  Saved: {save_path}")

    plt.close()


def plot_roc_curve(y_true, y_proba, save_path=None):
    """
    Plot ROC curve.

    Args:
        y_true: True labels
        y_proba: Predicted probabilities
        save_path: Path to save the plot (optional)
    """
    fpr, tpr, _ = roc_curve(y_true, y_proba)
    roc_auc = auc(fpr, tpr)

    plt.figure(figsize=(8, 6))
    plt.plot(
        fpr, tpr, color="darkorange", lw=2, label=f"ROC curve (AUC = {roc_auc:.3f})"
    )
    plt.plot([0, 1], [0, 1], color="navy", lw=2, linestyle="--", label="Random")
    plt.xlim([0.0, 1.0])
    plt.ylim([0.0, 1.05])
    plt.xlabel("False Positive Rate")
    plt.ylabel("True Positive Rate")
    plt.title("ROC Curve - Delay Classification")
    plt.legend(loc="lower right")
    plt.grid(True, alpha=0.3)
    plt.tight_layout()

    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches="tight")
        print(f"  Saved: {save_path}")

    plt.close()


def plot_prediction_distribution(y_true, y_pred, save_path=None):
    """
    Plot distribution of predicted vs actual delay durations.

    Args:
        y_true: True delay durations
        y_pred: Predicted delay durations
        save_path: Path to save the plot (optional)
    """
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # Scatter plot
    axes[0].scatter(y_true, y_pred, alpha=0.5, s=20)
    axes[0].plot(
        [y_true.min(), y_true.max()], [y_true.min(), y_true.max()], "r--", lw=2
    )
    axes[0].set_xlabel("Actual Delay (minutes)")
    axes[0].set_ylabel("Predicted Delay (minutes)")
    axes[0].set_title("Predicted vs Actual Delay Duration")
    axes[0].grid(True, alpha=0.3)

    # Residuals plot
    residuals = y_true - y_pred
    axes[1].scatter(y_pred, residuals, alpha=0.5, s=20)
    axes[1].axhline(y=0, color="r", linestyle="--", lw=2)
    axes[1].set_xlabel("Predicted Delay (minutes)")
    axes[1].set_ylabel("Residuals (minutes)")
    axes[1].set_title("Residuals Plot")
    axes[1].grid(True, alpha=0.3)

    plt.tight_layout()

    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches="tight")
        print(f"  Saved: {save_path}")

    plt.close()


def evaluate_models(
    delay_data_path="data/clean_data/final_ttc_data.csv",
    climate_data_path="./data",
    model_dir="models",
    output_dir="evaluation",
    years=None,
):
    """
    Comprehensive model evaluation with visualizations.

    Args:
        delay_data_path: Path to cleaned delay data
        climate_data_path: Path to climate data directory
        model_dir: Directory containing trained models
        output_dir: Directory to save evaluation results
        years: Years to use for evaluation
    """
    if years is None:
        years = ["2018", "2019", "2020", "2021", "2022"]

    print("=" * 60)
    print("MODEL EVALUATION")
    print("=" * 60)

    # Create output directory
    os.makedirs(output_dir, exist_ok=True)

    # Load models
    print("\nLoading trained models...")
    models = load_saved_models(model_dir)

    # Load and prepare data
    print("Loading and preparing data...")
    df = load_and_prepare_features(delay_data_path, climate_data_path, years=years)

    # Prepare features for evaluation
    from sklearn.model_selection import train_test_split

    from src.models import prepare_features_for_modeling

    X, y_class, y_reg, feature_names, encoders = prepare_features_for_modeling(
        df, encoders=models["encoders"], fit=False
    )

    # Split data (using same random_state as training)
    X_train, X_test, y_class_train, y_class_test = train_test_split(
        X, y_class, test_size=0.2, random_state=42, stratify=y_class
    )

    # Get indices for regression (only delayed cases)
    train_delayed_idx = y_class_train == 1
    test_delayed_idx = y_class_test == 1

    X_test_reg = X_test[test_delayed_idx]
    y_test_reg = y_reg.iloc[X_test.index[test_delayed_idx]]

    print(f"\nEvaluation dataset: {len(X_test)} samples (classification)")
    print(f"Delayed cases: {len(X_test_reg)} samples (regression)")

    # Classification evaluation
    print("\n" + "=" * 60)
    print("CLASSIFICATION MODEL EVALUATION")
    print("=" * 60)

    y_class_pred = models["classification_model"].predict(X_test)
    y_class_proba = models["classification_model"].predict_proba(X_test)[:, 1]

    from sklearn.metrics import (
        accuracy_score,
        classification_report,
        f1_score,
        precision_score,
        recall_score,
    )

    print(f"\nAccuracy: {accuracy_score(y_class_test, y_class_pred):.4f}")
    print(f"Precision: {precision_score(y_class_test, y_class_pred):.4f}")
    print(f"Recall: {recall_score(y_class_test, y_class_pred):.4f}")
    print(f"F1-Score: {f1_score(y_class_test, y_class_pred):.4f}")
    print("\nClassification Report:")
    print(classification_report(y_class_test, y_class_pred))

    # Plot confusion matrix
    print("\nGenerating visualizations...")
    plot_confusion_matrix(
        y_class_test,
        y_class_pred,
        save_path=os.path.join(output_dir, "confusion_matrix.png"),
    )

    # Plot ROC curve
    plot_roc_curve(
        y_class_test, y_class_proba, save_path=os.path.join(output_dir, "roc_curve.png")
    )

    # Feature importance
    print("\n" + "=" * 60)
    print("FEATURE IMPORTANCE ANALYSIS")
    print("=" * 60)

    importance = get_feature_importance(models, feature_names, top_n=20)

    print("\nTop 10 Features for Classification:")
    print(importance["classification"].head(10).to_string(index=False))

    print("\nTop 10 Features for Regression:")
    print(importance["regression"].head(10).to_string(index=False))

    # Plot feature importance
    plot_feature_importance(
        importance["classification"],
        "Top Features - Classification Model",
        save_path=os.path.join(output_dir, "feature_importance_classification.png"),
    )

    plot_feature_importance(
        importance["regression"],
        "Top Features - Regression Model",
        save_path=os.path.join(output_dir, "feature_importance_regression.png"),
    )

    # Regression evaluation
    print("\n" + "=" * 60)
    print("REGRESSION MODEL EVALUATION")
    print("=" * 60)

    y_reg_pred = models["regression_model"].predict(X_test_reg)

    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

    mae = mean_absolute_error(y_test_reg, y_reg_pred)
    rmse = np.sqrt(mean_squared_error(y_test_reg, y_reg_pred))
    r2 = r2_score(y_test_reg, y_reg_pred)

    print(f"\nMean Absolute Error: {mae:.2f} minutes")
    print(f"Root Mean Squared Error: {rmse:.2f} minutes")
    print(f"R² Score: {r2:.4f}")

    # Plot prediction distribution
    plot_prediction_distribution(
        y_test_reg.values,
        y_reg_pred,
        save_path=os.path.join(output_dir, "regression_predictions.png"),
    )

    # Save feature importance to CSV
    importance["classification"].to_csv(
        os.path.join(output_dir, "feature_importance_classification.csv"), index=False
    )
    importance["regression"].to_csv(
        os.path.join(output_dir, "feature_importance_regression.csv"), index=False
    )

    print("\n" + "=" * 60)
    print("EVALUATION COMPLETE")
    print("=" * 60)
    print(f"\nResults saved to: {output_dir}/")
    print("  - confusion_matrix.png")
    print("  - roc_curve.png")
    print("  - feature_importance_classification.png")
    print("  - feature_importance_regression.png")
    print("  - regression_predictions.png")
    print("  - feature_importance_classification.csv")
    print("  - feature_importance_regression.csv")
