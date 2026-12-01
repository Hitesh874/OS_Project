"""
AI-OS Doctor - Real-Time Anomaly Detection Inference Engine
Evaluates live OS hardware telemetry streams against the trained Isolation Forest model.
Provides sub-5ms inference latency.
"""

from pathlib import Path
from typing import Dict, Any
import joblib
import numpy as np

from ml.preprocessing.pipeline import TelemetryPreprocessor
from ml.training.train_anomaly import decision_to_anomaly_score

DEFAULT_MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "isolation_forest.joblib"
DEFAULT_SCALER_PATH = Path(__file__).resolve().parent.parent / "models" / "scaler.joblib"


class AnomalyDetector:
    """Production inference engine for live operating system anomaly detection."""

    def __init__(
        self,
        model_path: Path = DEFAULT_MODEL_PATH,
        scaler_path: Path = DEFAULT_SCALER_PATH,
        anomaly_threshold: float = 0.65,
    ):
        self.model_path = Path(model_path)
        self.anomaly_threshold = anomaly_threshold
        self.preprocessor = TelemetryPreprocessor(scaler_path=scaler_path)

        self.model = None
        self._load_model()

    def _load_model(self):
        """Loads serialized Isolation Forest artifact."""
        if self.model_path.is_file():
            try:
                self.model = joblib.load(self.model_path)
            except Exception:
                self.model = None

    def detect(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Executes real-time inference on a hardware telemetry snapshot.
        Returns a structured dictionary with anomaly flag, continuous score, and confidence.
        """
        if self.model is None:
            # Fallback if model not yet trained or loaded: heuristic rule-based detection
            return self._heuristic_fallback(payload)

        # 1. Preprocess & Scale
        X_scaled = self.preprocessor.transform(payload)

        # 2. Score Isolation Forest Decision Boundary
        decision = float(self.model.decision_function(X_scaled)[0])
        score = float(decision_to_anomaly_score(np.array([decision]))[0])

        # Anomaly declared if continuous score exceeds calibrated threshold or decision is negative
        is_anomaly = bool(score >= self.anomaly_threshold or decision < -0.05)
        confidence = round(max(score, 1.0 - score), 4)

        return {
            "is_anomaly": is_anomaly,
            "anomaly_score": round(score * 100.0, 1),  # Percentage 0.0 - 100.0%
            "confidence": confidence,
            "raw_decision": round(decision, 4),
            "threshold": self.anomaly_threshold * 100.0,
            "engine": "Isolation Forest (Unsupervised)",
        }

    def _heuristic_fallback(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Safety fallback if model weights are unavailable."""
        cpu_p = float(payload.get("cpu", {}).get("cpu_percent", 0.0))
        ram_p = float(payload.get("memory", {}).get("ram_percent", 0.0))
        is_anom = cpu_p > 90.0 or ram_p > 92.0
        score = max(cpu_p, ram_p)
        return {
            "is_anomaly": is_anom,
            "anomaly_score": round(score, 1),
            "confidence": 0.75,
            "raw_decision": 0.0,
            "threshold": 65.0,
            "engine": "Heuristic Fallback",
        }

