"""
AI-OS Doctor - Telemetry Feature Preprocessing Pipeline
Extracts, validates, and normalizes hardware counters for machine learning training and inference.
"""

from pathlib import Path
from typing import Dict, Any, List, Union
import joblib
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

FEATURE_COLUMNS = [
    "cpu_percent",
    "ram_percent",
    "disk_percent",
    "disk_write_mbs",
    "disk_read_mbs",
    "net_sent_kbs",
    "net_recv_kbs",
    "process_count",
    "ctx_switches_per_sec",
    "page_faults_per_sec",
]

DEFAULT_SCALER_PATH = Path(__file__).resolve().parent.parent / "models" / "scaler.joblib"


class TelemetryPreprocessor:
    """Preprocesses multidimensional operating system telemetry for model ingestion."""

    def __init__(self, scaler_path: Path = DEFAULT_SCALER_PATH):
        self.feature_columns = FEATURE_COLUMNS
        self.scaler_path = Path(scaler_path)
        self.scaler = StandardScaler()
        self.is_fitted = False

        if self.scaler_path.is_file():
            try:
                self.scaler = joblib.load(self.scaler_path)
                self.is_fitted = True
            except Exception:
                self.is_fitted = False

    def extract_features_from_dict(self, payload: Dict[str, Any]) -> np.ndarray:
        """
        Extracts raw numerical vector from standard agent telemetry payload dictionary.
        Handles nested payload formats or flattened payloads.
        """
        if "cpu" in payload and isinstance(payload["cpu"], dict):
            # Nested payload from agent
            vector = [
                float(payload.get("cpu", {}).get("cpu_percent", 0.0)),
                float(payload.get("memory", {}).get("ram_percent", 0.0)),
                float(payload.get("disk", {}).get("disk_percent", 0.0)),
                float(payload.get("disk", {}).get("disk_write_mbs", 0.0)),
                float(payload.get("disk", {}).get("disk_read_mbs", 0.0)),
                float(payload.get("network", {}).get("net_sent_kbs", 0.0)),
                float(payload.get("network", {}).get("net_recv_kbs", 0.0)),
                float(payload.get("process", {}).get("process_count", 0)),
                float(payload.get("cpu", {}).get("ctx_switches_per_sec", 0.0)),
                float(payload.get("memory", {}).get("page_faults_per_sec", 0.0)),
            ]
        else:
            # Flattened dictionary (e.g. from database row or CSV)
            vector = [float(payload.get(col, 0.0)) for col in self.feature_columns]

        return np.array(vector, dtype=np.float32).reshape(1, -1)

    def fit(self, df: pd.DataFrame) -> "TelemetryPreprocessor":
        """Fits StandardScaler on feature subset of telemetry dataframe."""
        X = df[self.feature_columns].values
        self.scaler.fit(X)
        self.is_fitted = True
        self.scaler_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self.scaler, self.scaler_path)
        return self

    def transform(self, data: Union[pd.DataFrame, np.ndarray, Dict[str, Any]]) -> np.ndarray:
        """Transforms raw telemetry inputs into normalized feature tensors."""
        if isinstance(data, dict):
            raw_matrix = self.extract_features_from_dict(data)
        elif isinstance(data, pd.DataFrame):
            raw_matrix = data[self.feature_columns].values
        else:
            raw_matrix = np.array(data)

        if self.is_fitted:
            return self.scaler.transform(raw_matrix)
        # Fallback: identity if scaler not yet fitted
        return raw_matrix

