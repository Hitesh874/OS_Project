"""
AI-OS Doctor - Real-Time Performance Degradation Risk Inference Engine
Predicts the forward-looking probability of system degradation using the trained Random Forest model.
Optimized for single-row real-time streaming inference (<10ms).
"""

from pathlib import Path
from typing import Dict, Any, List
import joblib
import numpy as np

from ml.preprocessing.pipeline import TelemetryPreprocessor, FEATURE_COLUMNS

DEFAULT_MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "degradation_rf.joblib"
DEFAULT_SCALER_PATH = Path(__file__).resolve().parent.parent / "models" / "scaler.joblib"


class DegradationPredictor:
    """Inference engine estimating operating system degradation risk probabilities."""

    def __init__(
        self,
        model_path: Path = DEFAULT_MODEL_PATH,
        scaler_path: Path = DEFAULT_SCALER_PATH,
    ):
        self.model_path = Path(model_path)
        self.preprocessor = TelemetryPreprocessor(scaler_path=scaler_path)
        self.model = None
        self._load_model()

    def _load_model(self):
        """Loads serialized Random Forest model artifact and optimizes for streaming inference."""
        if self.model_path.is_file():
            try:
                self.model = joblib.load(self.model_path)
                # Optimize single-row latency by disabling multi-threading synchronization overhead
                self.model.n_jobs = 1
            except Exception:
                self.model = None

    def predict_risk(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Executes real-time degradation risk estimation on a hardware telemetry snapshot.
        Returns continuous risk percentage (0-100%), qualitative level (LOW/MODERATE/CRITICAL),
        and top contributing metrics.
        """
        if self.model is None:
            return self._heuristic_fallback(payload)

        # 1. Preprocess & Scale
        X_scaled = self.preprocessor.transform(payload)

        # 2. Compute Class Probabilities
        probabilities = self.model.predict_proba(X_scaled)[0]
        # Probability of class 1 (Degradation / Outlier)
        risk_prob = float(probabilities[1]) if len(probabilities) > 1 else float(probabilities[0])
        risk_percent = round(risk_prob * 100.0, 1)

        # 3. Categorize Risk Tier
        if risk_percent >= 70.0:
            risk_level = "CRITICAL"
        elif risk_percent >= 40.0:
            risk_level = "MODERATE"
        else:
            risk_level = "LOW"

        # 4. Identify Top Contributing Metrics
        top_factors = self._extract_contributing_factors(payload, X_scaled[0])

        return {
            "degradation_risk": risk_percent,
            "risk_level": risk_level,
            "probability": round(risk_prob, 4),
            "top_risk_factors": top_factors,
            "model": "Random Forest Classifier (Supervised)",
        }

    def _extract_contributing_factors(self, payload: Dict[str, Any], scaled_vector: np.ndarray) -> List[str]:
        """Identifies which telemetry dimensions exhibit abnormal standardized deviations."""
        factors = []
        cpu_p = float(payload.get("cpu", {}).get("cpu_percent", payload.get("cpu_percent", 0.0)))
        ram_p = float(payload.get("memory", {}).get("ram_percent", payload.get("ram_percent", 0.0)))
        disk_w = float(payload.get("disk", {}).get("disk_write_mbs", payload.get("disk_write_mbs", 0.0)))
        faults = float(payload.get("memory", {}).get("page_faults_per_sec", payload.get("page_faults_per_sec", 0.0)))

        if cpu_p > 75.0:
            factors.append(f"Elevated CPU utilization ({cpu_p:.1f}%)")
        if ram_p > 85.0:
            factors.append(f"High memory saturation ({ram_p:.1f}%)")
        if disk_w > 50.0:
            factors.append(f"Heavy storage controller write load ({disk_w:.1f} MB/s)")
        if faults > 300.0:
            factors.append(f"Active virtual memory page thrashing ({faults:.0f}/s)")

        if not factors:
            factors.append("Hardware metrics within typical operational envelopes")

        return factors

    def _heuristic_fallback(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback rule evaluation if ML weights are uninitialized."""
        cpu_p = float(payload.get("cpu", {}).get("cpu_percent", 0.0))
        ram_p = float(payload.get("memory", {}).get("ram_percent", 0.0))
        risk = max(cpu_p, ram_p)
        return {
            "degradation_risk": round(risk, 1),
            "risk_level": "CRITICAL" if risk > 80 else ("MODERATE" if risk > 50 else "LOW"),
            "probability": round(risk / 100.0, 4),
            "top_risk_factors": ["Heuristic evaluation"],
            "model": "Heuristic Fallback",
        }
