# Model Improvement Recommendations

This document outlines prioritized recommendations for improving the WaitWise TTC delay prediction model.

## Current Performance

### Classification Model
- **Accuracy**: ~79%
- **AUC**: 0.879
- **Precision**: 73%
- **Recall**: 83%

### Regression Model
- **MAE**: 5.06 minutes
- **RMSE**: 17.77 minutes
- **R²**: 0.20 (low - main area for improvement)

---

## Priority 1: Hyperparameter Tuning (HIGHEST IMPACT) ⭐⭐⭐

**Expected Improvement**: 2-5% accuracy increase, better generalization

### Implementation
- Use `RandomizedSearchCV` or `GridSearchCV` to optimize:
  - `n_estimators`: [100, 200, 300, 500]
  - `max_depth`: [10, 15, 20, 25, None]
  - `min_samples_split`: [2, 5, 10, 20]
  - `min_samples_leaf`: [1, 2, 4, 8]
  - `max_features`: ['sqrt', 'log2', None]
  - `bootstrap`: [True, False]

### Benefits
- Automatically finds best hyperparameters
- Prevents overfitting/underfitting
- Better generalization to unseen data

---

## Priority 2: Improve Regression Model (HIGH IMPACT) ⭐⭐⭐

**Expected Improvement**: R² from 0.20 → 0.40-0.50

### Strategy A: Log-Transform Target Variable
Delay durations are right-skewed. Transform to log scale:
```python
y_reg_log = np.log1p(y_reg)  # log(1 + delay) handles zeros
# Train on log scale, then exp() predictions
```

### Strategy B: Separate Models by Delay Range
Train specialized models for different delay magnitudes:
- Small delays (0-5 min)
- Medium delays (5-15 min)  
- Large delays (15+ min)

### Strategy C: Enhanced Regularization
- Increase `min_samples_split` and `min_samples_leaf`
- Use `max_features=0.8` to prevent overfitting
- Slightly reduce `max_depth`

---

## Priority 3: Feature Engineering Enhancements (MEDIUM IMPACT) ⭐⭐

### A. Cyclical Encoding for Time Features
Convert circular time features to sin/cos:
```python
df['hour_sin'] = np.sin(2 * np.pi * df['hour'] / 24)
df['hour_cos'] = np.cos(2 * np.pi * df['hour'] / 24)
df['month_sin'] = np.sin(2 * np.pi * df['month'] / 12)
df['month_cos'] = np.cos(2 * np.pi * df['month'] / 12)
df['day_of_week_sin'] = np.sin(2 * np.pi * df['day_of_week'] / 7)
df['day_of_week_cos'] = np.cos(2 * np.pi * df['day_of_week'] / 7)
```

**Why**: Helps model understand that 23:59 → 00:00 is close, not far apart.

### B. Interaction Features
Create meaningful interactions:
```python
df['hour_x_day_of_week'] = df['hour'] * df['day_of_week']
df['rush_hour_x_weekend'] = df['is_rush_hour'] * (1 - df['is_weekend'])
df['station_x_line'] = df['Station_encoded'] * df['Line_encoded']
```

### C. Aggregated Historical Features
Add station/line-level statistics:
- Mean delay by station (historical)
- Mean delay by line (historical)
- Delay frequency by station
- Delay frequency by line

---

## Priority 4: Handle Class Imbalance (MEDIUM IMPACT) ⭐⭐

### Check Delay Rate
If delay rate < 30% or > 70%, use class balancing:

```python
# Option 1: Automatic balancing
RandomForestClassifier(class_weight='balanced', ...)

# Option 2: Manual weights
from sklearn.utils.class_weight import compute_class_weight
class_weights = compute_class_weight('balanced', classes=np.unique(y_train), y=y_train)
class_weight_dict = dict(zip(np.unique(y_train), class_weights))
RandomForestClassifier(class_weight=class_weight_dict, ...)
```

---

## Priority 5: Feature Selection (MEDIUM IMPACT) ⭐⭐

Remove low-importance features to reduce overfitting:

```python
# After initial training, identify low-importance features
feature_importance = pd.DataFrame({
    'feature': feature_names,
    'importance': model.feature_importances_
}).sort_values('importance', ascending=False)

# Keep only top features or above threshold
threshold = feature_importance['importance'].quantile(0.1)  # Remove bottom 10%
high_importance_features = feature_importance[
    feature_importance['importance'] > threshold
]['feature'].tolist()
```

---

## Priority 6: Cross-Validation (MEDIUM IMPACT) ⭐⭐

Use cross-validation for more robust evaluation:

```python
from sklearn.model_selection import cross_val_score

cv_scores = cross_val_score(
    model, X_train, y_train, 
    cv=5, 
    scoring='roc_auc'
)
print(f"CV AUC: {cv_scores.mean():.4f} (+/- {cv_scores.std() * 2:.4f})")
```

---

## Priority 7: Ensemble Methods (LOW PRIORITY) ⭐

Combine multiple models for better performance:

```python
from sklearn.ensemble import GradientBoostingClassifier, VotingClassifier

ensemble = VotingClassifier(
    estimators=[
        ('rf', RandomForestClassifier(...)),
        ('gb', GradientBoostingClassifier(...))
    ],
    voting='soft'
)
```

---

## Expected Improvements Summary

| Improvement | Classification Accuracy | Regression R² | Implementation Effort |
|------------|------------------------|---------------|---------------------|
| Hyperparameter Tuning | 79% → 82-85% | 0.20 → 0.25-0.30 | Medium |
| Log Transform (Regression) | - | 0.20 → 0.35-0.45 | Easy |
| Cyclical Encoding | +1-2% | +0.05-0.10 | Easy |
| Interaction Features | +0.5-1% | +0.03-0.05 | Easy |
| Class Balancing | +1-2% | - | Easy |
| Feature Selection | +0.5-1% | +0.02-0.05 | Medium |
| Ensemble Methods | +1-2% | +0.05-0.10 | Hard |

**Target Goals**:
- Classification: 82-85% accuracy
- Regression: R² = 0.40-0.50 (realistic for delay prediction)
- MAE: Reduce from 5.06 to 4.0-4.5 minutes

---

## Implementation Order Recommendation

1. **Start with**: Hyperparameter tuning + Log-transform for regression
2. **Then add**: Cyclical encoding + Interaction features
3. **Finally**: Feature selection + Cross-validation
4. **Optional**: Ensemble methods if needed

---

## Notes

- R² of 0.5 is **good** for delay prediction (not bad!)
- R² of 1.0 is unrealistic due to inherent randomness in delays
- Focus on MAE reduction (user-facing metric)
- Regular retraining with new data maintains performance

