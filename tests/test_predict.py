# tests/test_predict.py

import sys
from pathlib import Path

# Add parent directory to path to import src modules
sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd
import pytest

from src.predict import load_models, predict_delay, prepare_prediction_features


def test_load_models():
    """Test loading trained models."""
    print("=" * 60)
    print("Testing: load_models()")
    print("=" * 60)

    try:
        models = load_models("models")

        assert "classification_model" in models, "Should have classification model"
        assert "regression_model" in models, "Should have regression model"
        assert "encoders" in models, "Should have encoders"
        assert "feature_names" in models, "Should have feature names"
        assert len(models["feature_names"]) > 0, "Should have feature names"

        print("✓ Successfully loaded all models and components")
        print(f"  Number of features: {len(models['feature_names'])}")

    except FileNotFoundError:
        pytest.skip("Models not found. Run train_models.py first.")


def test_predict_delay_basic():
    """Test basic prediction functionality."""
    print("\n" + "=" * 60)
    print("Testing: predict_delay() - Basic")
    print("=" * 60)

    try:
        prediction = predict_delay(
            date="2022-03-15",
            time="08:30",
            line="YU",
            station="BLOOR STATION",
        )

        assert "will_delay" in prediction, "Should have will_delay"
        assert "delay_probability" in prediction, "Should have delay_probability"
        assert "delay_duration" in prediction, "Should have delay_duration"

        assert isinstance(prediction["will_delay"], bool), "will_delay should be bool"
        assert 0 <= prediction["delay_probability"] <= 1, "probability should be 0-1"
        assert prediction["delay_duration"] >= 0, "delay_duration should be >= 0"

        print("✓ Prediction successful")
        print(f"  Will delay: {prediction['will_delay']}")
        print(f"  Probability: {prediction['delay_probability']:.2%}")
        print(f"  Duration: {prediction['delay_duration']:.1f} minutes")

    except FileNotFoundError:
        pytest.skip("Models not found. Run train_models.py first.")


def test_predict_delay_with_hour():
    """Test prediction with hour as integer."""
    print("\n" + "=" * 60)
    print("Testing: predict_delay() - With Hour Integer")
    print("=" * 60)

    try:
        prediction = predict_delay(
            date="2022-03-15",
            time=17,  # Integer hour
            line="BD",
            station="SPADINA BD STATION",
        )

        assert "will_delay" in prediction, "Should have will_delay"
        assert "delay_probability" in prediction, "Should have delay_probability"

        print("✓ Prediction with integer hour successful")

    except FileNotFoundError:
        pytest.skip("Models not found. Run train_models.py first.")


def test_prepare_prediction_features():
    """Test feature preparation for prediction."""
    print("\n" + "=" * 60)
    print("Testing: prepare_prediction_features()")
    print("=" * 60)

    try:
        models = load_models("models")

        features = prepare_prediction_features(
            date="2022-03-15",
            time="08:30",
            line="YU",
            station="BLOOR STATION",
            bound="N",
            code="MUNCA",
            encoders=models["encoders"],
            feature_names=models["feature_names"],
        )

        # Features should be a DataFrame
        assert isinstance(features, pd.DataFrame), "Features should be DataFrame"
        assert len(features) == 1, "Should have one row"
        assert len(features.columns) == len(models["feature_names"]), (
            "Should have same number of features as model expects"
        )

        print("✓ Feature preparation successful")
        print(f"  Number of features: {len(features.columns)}")

    except FileNotFoundError:
        pytest.skip("Models not found. Run train_models.py first.")


def test_predict_delay_multiple_scenarios():
    """Test predictions for different scenarios."""
    print("\n" + "=" * 60)
    print("Testing: predict_delay() - Multiple Scenarios")
    print("=" * 60)

    scenarios = [
        {
            "date": "2022-01-15",
            "time": "08:00",
            "line": "YU",
            "station": "BLOOR STATION",
        },
        {
            "date": "2022-06-15",
            "time": "17:30",
            "line": "BD",
            "station": "SPADINA BD STATION",
        },
        {
            "date": "2022-12-15",
            "time": "12:00",
            "line": "SRT",
            "station": "KENNEDY SRT STATION",
        },
    ]

    try:
        for i, scenario in enumerate(scenarios, 1):
            prediction = predict_delay(**scenario)

            assert "will_delay" in prediction, f"Scenario {i}: Should have will_delay"
            assert "delay_probability" in prediction, (
                f"Scenario {i}: Should have probability"
            )
            assert "delay_duration" in prediction, f"Scenario {i}: Should have duration"

            print(f"  Scenario {i}: Delay prob={prediction['delay_probability']:.2%}")

        print("✓ All scenarios predicted successfully")

    except FileNotFoundError:
        pytest.skip("Models not found. Run train_models.py first.")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
