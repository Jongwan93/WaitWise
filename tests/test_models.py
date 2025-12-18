# tests/test_models.py

import sys
from pathlib import Path

# Add parent directory to path to import src modules
sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd
import pytest

from src.models import (
    encode_categorical_features,
    prepare_features_for_modeling,
)


def test_encode_categorical_features():
    """Test encoding categorical features."""
    print("=" * 60)
    print("Testing: encode_categorical_features()")
    print("=" * 60)

    df = pd.DataFrame(
        {
            "Line": ["YU", "BD", "SRT", "YU", "BD"],
            "Station": ["A", "B", "C", "A", "B"],
            "Bound": ["N", "S", "N", "S", "N"],
        }
    )

    # Test fitting encoders
    encoded_df, encoders = encode_categorical_features(
        df, categorical_cols=["Line", "Station", "Bound"], fit=True
    )

    assert "Line_encoded" in encoded_df.columns, "Should have Line_encoded"
    assert "Station_encoded" in encoded_df.columns, "Should have Station_encoded"
    assert "Bound_encoded" in encoded_df.columns, "Should have Bound_encoded"

    # Encoded values should be numeric
    assert encoded_df["Line_encoded"].dtype in ["int64", "int32"], (
        "Encoded values should be integers"
    )

    assert len(encoders) == 3, "Should have 3 encoders"

    print("✓ Successfully encoded categorical features")
    print(f"  Created {len(encoders)} encoders")


def test_encode_categorical_features_transform():
    """Test transforming with existing encoders."""
    print("\n" + "=" * 60)
    print("Testing: encode_categorical_features() - Transform")
    print("=" * 60)

    # Fit encoders on training data
    train_df = pd.DataFrame(
        {
            "Line": ["YU", "BD", "SRT"],
            "Station": ["A", "B", "C"],
        }
    )
    _, encoders = encode_categorical_features(
        train_df, categorical_cols=["Line", "Station"], fit=True
    )

    # Transform test data
    test_df = pd.DataFrame(
        {
            "Line": ["YU", "BD", "YU"],  # All seen before
            "Station": ["A", "B", "A"],  # All seen before
        }
    )

    encoded_test, _ = encode_categorical_features(
        test_df, categorical_cols=["Line", "Station"], encoders=encoders, fit=False
    )

    assert "Line_encoded" in encoded_test.columns, "Should have Line_encoded"
    assert "Station_encoded" in encoded_test.columns, "Should have Station_encoded"

    print("✓ Successfully transformed with existing encoders")


def test_encode_categorical_features_unseen_categories():
    """Test handling unseen categories."""
    print("\n" + "=" * 60)
    print("Testing: encode_categorical_features() - Unseen Categories")
    print("=" * 60)

    # Fit encoders on training data
    train_df = pd.DataFrame(
        {
            "Line": ["YU", "BD"],
            "Station": ["A", "B"],
        }
    )
    _, encoders = encode_categorical_features(
        train_df, categorical_cols=["Line", "Station"], fit=True
    )

    # Transform test data with unseen category
    test_df = pd.DataFrame(
        {
            "Line": ["YU", "NEW_LINE"],  # NEW_LINE is unseen
            "Station": ["A", "B"],
        }
    )

    encoded_test, _ = encode_categorical_features(
        test_df, categorical_cols=["Line", "Station"], encoders=encoders, fit=False
    )

    # Should not crash, should handle unseen category
    assert "Line_encoded" in encoded_test.columns, "Should have Line_encoded"
    assert len(encoded_test) == 2, "Should have 2 rows"

    print("✓ Successfully handled unseen categories")


def test_prepare_features_for_modeling():
    """Test preparing features for modeling."""
    print("\n" + "=" * 60)
    print("Testing: prepare_features_for_modeling()")
    print("=" * 60)

    # Create sample data with all required columns
    df = pd.DataFrame(
        {
            "Date": pd.date_range("2018-01-01", periods=10, freq="D"),
            "Time": ["08:30"] * 10,
            "Line": ["YU", "BD"] * 5,
            "Station": [f"STATION_{i}" for i in range(10)],
            "Bound": ["N", "S"] * 5,
            "Code": ["MUNCA"] * 10,
            "Min Delay": [0, 5, 0, 10, 0, 3, 0, 8, 0, 15],
        }
    )

    # Add time features (normally created by create_time_features)
    from src.features import create_time_features

    df = create_time_features(df)
    df["delay_flag"] = (df["Min Delay"] > 0).astype(int)

    # Prepare features
    X, y_class, y_reg, feature_names, encoders = prepare_features_for_modeling(
        df, fit=True
    )

    assert len(X) == len(df), "Should have same number of rows"
    assert len(feature_names) > 0, "Should have feature names"
    assert len(X.columns) == len(feature_names), "X should have expected features"
    assert len(y_class) == len(df), "y_class should match data length"
    assert len(y_reg) == len(df), "y_reg should match data length"
    assert len(encoders) > 0, "Should have encoders"

    print("✓ Successfully prepared features")
    print(f"  Features: {len(feature_names)}")
    print(f"  Samples: {len(X)}")
    print(f"  Encoders: {len(encoders)}")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
