"""
AI-OS Doctor - Performance Degradation Prediction Training Routine
Compares a baseline Logistic Regression model against a champion Random Forest Classifier.
Evaluates using Precision, Recall, F1-Score, ROC-AUC, and Feature Importances.
"""

import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    confusion_matrix,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
)

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
from ml.preprocessing.pipeline import TelemetryPreprocessor, FEATURE_COLUMNS

RAW_DATASET_PATH = PROJECT_ROOT / "ml" / "data" / "raw" / "benchmark_dataset.csv"
MODEL_SAVE_PATH = PROJECT_ROOT / "ml" / "models" / "degradation_rf.joblib"
EVALUATION_PATH = PROJECT_ROOT / "ml" / "evaluation" / "degradation_comparison.json"


def train_degradation_models(
    dataset_path: Path = RAW_DATASET_PATH,
    model_save_path: Path = MODEL_SAVE_PATH,
) -> dict:
    """Trains baseline Logistic Regression vs champion Random Forest classifier."""
    print("=" * 80)
    print("  AI-OS DOCTOR: TRAINING PERFORMANCE DEGRADATION PREDICTORS")
    print("=" * 80)

    if not dataset_path.is_file():
        raise FileNotFoundError(f"Dataset not found at {dataset_path}. Run Phase 6 collection first.")

    df = pd.read_csv(dataset_path)
    print(f"[+] Loaded empirical dataset: {df.shape[0]} rows, {df.shape[1]} features.")

    # 1. Feature Preprocessing
    preprocessor = TelemetryPreprocessor()
    X = preprocessor.transform(df)
    
    # Target: 1 for Degradation Risk / Anomaly, 0 for Stable Normal
    y = df["is_anomaly"].values

    # Stratified Train/Test Split (70% train, 30% validation)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.30, random_state=42, stratify=y
    )
    print(f"[+] Data split: {X_train.shape[0]} training samples, {X_test.shape[0]} validation samples.")

    # 2. Baseline Model: L2-Regularized Logistic Regression
    print("\n--- Training Model 1: Baseline Logistic Regression ---")
    baseline = LogisticRegression(
        max_iter=1000,
        class_weight="balanced",
        random_state=42,
    )
    baseline.fit(X_train, y_train)
    y_pred_base = baseline.predict(X_test)
    y_prob_base = baseline.predict_proba(X_test)[:, 1]

    # Baseline metrics
    tn_b, fp_b, fn_b, tp_b = confusion_matrix(y_test, y_pred_base).ravel()
    prec_base = float(precision_score(y_test, y_pred_base, zero_division=0))
    rec_base = float(recall_score(y_test, y_pred_base, zero_division=0))
    f1_base = float(f1_score(y_test, y_pred_base, zero_division=0))
    roc_base = float(roc_auc_score(y_test, y_prob_base))

    print(f"  * Confusion Matrix : TN={tn_b}, FP={fp_b}, FN={fn_b}, TP={tp_b}")
    print(f"  * Precision        : {prec_base:.4f} ({prec_base*100:.1f}%)")
    print(f"  * Recall           : {rec_base:.4f} ({rec_base*100:.1f}%)")
    print(f"  * F1-Score         : {f1_base:.4f}")
    print(f"  * ROC-AUC Score    : {roc_base:.4f}")

    # 3. Champion Model: Random Forest Classifier
    print("\n--- Training Model 2: Champion Random Forest Classifier ---")
    champion = RandomForestClassifier(
        n_estimators=100,
        max_depth=6,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
    )
    champion.fit(X_train, y_train)
    y_pred_rf = champion.predict(X_test)
    y_prob_rf = champion.predict_proba(X_test)[:, 1]

    # Champion metrics
    tn_rf, fp_rf, fn_rf, tp_rf = confusion_matrix(y_test, y_pred_rf).ravel()
    prec_rf = float(precision_score(y_test, y_pred_rf, zero_division=0))
    rec_rf = float(recall_score(y_test, y_pred_rf, zero_division=0))
    f1_rf = float(f1_score(y_test, y_pred_rf, zero_division=0))
    roc_rf = float(roc_auc_score(y_test, y_prob_rf))

    print(f"  * Confusion Matrix : TN={tn_rf}, FP={fp_rf}, FN={fn_rf}, TP={tp_rf}")
    print(f"  * Precision        : {prec_rf:.4f} ({prec_rf*100:.1f}%)")
    print(f"  * Recall           : {rec_rf:.4f} ({rec_rf*100:.1f}%)")
    print(f"  * F1-Score         : {f1_rf:.4f}")
    print(f"  * ROC-AUC Score    : {roc_rf:.4f}")

    # 4. Feature Importance Extraction (Mean Decrease in Impurity)
    importances = champion.feature_importances_
    feature_ranking = [
        {"feature": feat, "importance": round(float(imp), 4)}
        for feat, imp in sorted(zip(FEATURE_COLUMNS, importances), key=lambda x: x[1], reverse=True)
    ]

    print("\n--- Top Hardware Degradation Indicators (Feature Importance) ---")
    for idx, item in enumerate(feature_ranking[:5], 1):
        print(f"  {idx}. {item['feature']:<22} : {item['importance']*100:>5.1f}%")

    # 5. Persist Comparison & Artifacts
    comparison_summary = {
        "dataset_rows": int(X.shape[0]),
        "features": FEATURE_COLUMNS,
        "baseline_model": {
            "name": "Logistic Regression (L2 Regularized)",
            "precision": round(prec_base, 4),
            "recall": round(rec_base, 4),
            "f1_score": round(f1_base, 4),
            "roc_auc": round(roc_base, 4),
            "confusion_matrix": {"tn": int(tn_b), "fp": int(fp_b), "fn": int(fn_b), "tp": int(tp_b)},
        },
        "champion_model": {
            "name": "Random Forest Classifier (100 Trees)",
            "precision": round(prec_rf, 4),
            "recall": round(rec_rf, 4),
            "f1_score": round(f1_rf, 4),
            "roc_auc": round(roc_rf, 4),
            "confusion_matrix": {"tn": int(tn_rf), "fp": int(fp_rf), "fn": int(fn_rf), "tp": int(tp_rf)},
        },
        "feature_importances": feature_ranking,
        "champion_selected": "Random Forest Classifier",
    }

    # Save champion model
    model_save_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(champion, model_save_path)
    print(f"\n[+] Serialized champion model saved to: {model_save_path}")

    # Save evaluation summary
    EVALUATION_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(EVALUATION_PATH, "w", encoding="utf-8") as f:
        json.dump(comparison_summary, f, indent=2)
    print(f"[+] Model comparison metrics saved to: {EVALUATION_PATH}")
    print("=" * 80)

    return comparison_summary


if __name__ == "__main__":
    train_degradation_models()

