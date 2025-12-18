# Model Performance Issues & Findings

## Issue: Limited Hour-Based Prediction Variation

### Problem
The model shows very similar delay probabilities across different hours (e.g., 47.1% at 18:15 vs 47.5% at 23:15), which seems counterintuitive for rush hour vs late night predictions.

### Root Cause Analysis

1. **Feature Importance Imbalance**:
   - `Bound_encoded`: 32.2% importance
   - `Code_encoded`: 23.6% importance  
   - `hour`: Only 4.8% importance
   - When Bound/Code are set to "Unknown", these high-importance features dominate predictions

2. **Actual Data Patterns**:
   - For Bloor Station on YU line, actual delay rates don't show a clear "rush hour = more delays" pattern
   - Hour 18:00: 30.4% delay rate
   - Hour 23:00: 36.5% delay rate
   - Delay rates vary throughout the day but not in a predictable rush-hour pattern

3. **Model Behavior**:
   - Predictions cluster around 42-46% probability across hours
   - Limited sensitivity to hour changes when Bound/Code are "Unknown"
   - Model prioritizes location/operational features over temporal patterns

### Recommendations for Improvement

1. **Short-term (Dashboard)**:
   - Add note explaining that predictions are more accurate when Bound is specified
   - Show actual historical delay rates by hour for reference
   - Improve user guidance on selecting Bound values

2. **Medium-term (Feature Engineering)**:
   - Create interaction features (hour × bound, hour × station)
   - Add "is_rush_hour" boolean feature based on time windows
   - Create time-based categorical bins (morning rush, afternoon, evening rush, late night)

3. **Long-term (Model Improvement)**:
   - Try algorithms that handle feature interactions better (XGBoost, LightGBM, Neural Networks)
   - Re-train with better feature selection/engineering
   - Consider separate models for different time periods
   - Implement ensemble methods

### Current Model Performance

- **Classification Accuracy**: 79.3%
- **AUC**: 0.879
- **R² (Regression)**: 0.20

The model works well for overall delay prediction but struggles with fine-grained temporal patterns when key categorical features are unknown.

### Testing Results

Run `python scripts/diagnose_predictions.py` to see detailed diagnostic information.

