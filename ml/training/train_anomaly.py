"""Training script for unsupervised anomaly detection.
Creates an IsolationForest model on a synthetic (or real) telemetry dataset and persists it to `ml/models/anomaly.joblib`.
The script is safe to run repeatedly – it overwrites the existing model.
"""

import os
import pathlib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
import joblib

def decision_to_anomaly_score(decisions: np.ndarray) -> np.ndarray:
    """
    Transforms Isolation Forest decision function outputs to [0.0, 1.0] continuous anomaly scores.
    In Isolation Forest:
    - Normal instances have positive decision scores (> 0)
    - Anomalies have negative decision scores (< 0)
    """
    decisions = np.asarray(decisions, dtype=float)
    return 1.0 / (1.0 + np.exp(np.clip(decisions * 10.0, -50.0, 50.0)))

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "ml" / "data" / "telemetry.csv"  # optional real data
MODEL_PATH = PROJECT_ROOT / "ml" / "models" / "anomaly.joblib"

# ---------------------------------------------------------------------------
# Helper: Load dataset (synthetic fallback)
# ---------------------------------------------------------------------------
def load_dataset() -> pd.DataFrame:
    """Load telemetry CSV if it exists; otherwise generate synthetic data.
    Expected columns (a subset is sufficient for IsolationForest):
        cpu_percent, ram_percent, disk_percent, net_sent_kbs,
        net_recv_kbs, process_count, page_faults_per_sec, ctx_switches_per_sec
    """
    if DATA_PATH.is_file():
        df = pd.read_csv(DATA_PATH)
        print(f"Loaded real telemetry dataset with {len(df)} rows.")
        return df

    # Synthetic baseline normal data
    import numpy as np
    rng = np.random.default_rng(seed=42)
    n = 5000
    data = {
        "cpu_percent": rng.normal(loc=20, scale=5, size=n).clip(0, 100),
        "ram_percent": rng.normal(loc=45, scale=10, size=n).clip(0, 100),
        "disk_percent": rng.normal(loc=30, scale=8, size=n).clip(0, 100),
        "net_sent_kbs": rng.exponential(scale=50, size=n),
        "net_recv_kbs": rng.exponential(scale=60, size=n),
        "process_count": rng.integers(low=70, high=130, size=n),
        "page_faults_per_sec": rng.poisson(lam=2, size=n).astype(float),
        "ctx_switches_per_sec": rng.poisson(lam=150, size=n).astype(float),
    }
    df = pd.DataFrame(data)
    print(f"Generated synthetic normal dataset with {len(df)} rows.")
    return df

# ---------------------------------------------------------------------------
# Model training
# ---------------------------------------------------------------------------
def train_isolation_forest(df: pd.DataFrame) -> IsolationForest:
    features = [
        "cpu_percent",
        "ram_percent",
        "disk_percent",
        "net_sent_kbs",
        "net_recv_kbs",
        "process_count",
        "page_faults_per_sec",
        "ctx_switches_per_sec",
    ]
    X = df[features]
    # IsolationForest expects no missing values
    X = X.fillna(0)
    model = IsolationForest(
        n_estimators=150,
        max_samples="auto",
        contamination=0.02,  # Expect ~2% anomalies
        random_state=42,
    )
    model.fit(X)
    return model

# ---------------------------------------------------------------------------
# Main execution
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    df = load_dataset()
    model = train_isolation_forest(df)
    # Ensure target directory exists
    os.makedirs(MODEL_PATH.parent, exist_ok=True)
    joblib.dump(model, MODEL_PATH)
    print(f"IsolationForest model saved to {MODEL_PATH}")
