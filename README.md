# AI-OS Doctor
> **AI-Based Predictive Operating System Monitoring, Diagnosis & Self-Recovery Platform**

AI-OS Doctor is an end-to-end autonomous operating system health monitoring and self-recovery framework. It continuously collects OS hardware telemetry (CPU, RAM, Disk, Network, Processes, Page Faults, Context Switches), executes real-time AI anomaly detection and degradation forecasting, pinpoints probable root causes, and visualizes everything on a responsive web dashboard.

---

## 🚀 Instant Launch (Without Docker)

You can launch the entire stack (FastAPI Backend, AI Inference Engine, SQLite Database, Web Dashboard, and Local Telemetry Agent) with a single command:

### Option 1: Direct Python Command
```powershell
.venv\Scripts\python run_web.py
```

### Option 2: Windows Batch Script
Double-click `start.bat` or run:
```cmd
start.bat
```

Once launched, open your browser:
* 🌐 **Live Web Dashboard**: [http://localhost:8000/dashboard](http://localhost:8000/dashboard) (or [http://localhost:8000/](http://localhost:8000/))
* 📑 **Interactive Swagger API Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)

---

## 🌟 Architecture & Features

```
          USER WORKSTATION
                 │
        ┌────────▼────────┐
        │  OS AGENT       │
        │ CPU, RAM, Disk  │
        │ Network, Tasks  │
        │ Page Faults     │
        └────────┬────────┘
                 │ HTTP Telemetry (Every 3s)
                 ▼
      ┌─────────────────────┐
      │   FASTAPI BACKEND   │
      │ SQLite DB / Models  │
      └──────────┬──────────┘
                 │
        ┌────────▼────────┐
        │  AI / ML ENGINE │
        │ Isolation Forest│ (Unsupervised Anomaly Detection)
        │ Random Forest   │ (Supervised Degradation Prediction)
        │ Root Cause (RCA)│ (Probable Cause & Contributing Factors)
        └────────┬────────┘
                 │
                 ▼
      ┌─────────────────────┐
      │    WEB DASHBOARD    │
      │ Live Hardware Gauges│
      │ Real-time Charts    │
      │ Process Table       │
      │ OS Stress Lab 🧪    │
      │ Simulated Recovery  │
      └─────────────────────┘
```

### Key Modules:
1. **OS Monitoring Agent**: Cross-platform sampling using `psutil`, sending sanitized performance snapshots.
2. **AI Anomaly Detection**: Unsupervised `IsolationForest` continuously evaluating kernel and workload distributions.
3. **Degradation Prediction**: Supervised `RandomForestClassifier` forecasting performance degradation risks.
4. **Root Cause Analysis (RCA)**: Identifies the most probable bottleneck (e.g. Memory Pressure, CPU Burn) with statistical confidence and culprit process attribution.
5. **OS Stress Lab 🧪**: Real-time cockpit with CPU Burn, Memory Pressure, Disk Thrashing, and Process Burst buttons to demonstrate live anomaly detection and recovery in front of an evaluator or professor.
6. **Self-Recovery Simulation**: Shows projected Before vs. After stability scores with non-destructive remediation playbooks.

---

## 🧪 Running the Full Test Suite
All 77 unit and integration tests across the backend, agent, ML inference, database, stress lab, and recovery services can be executed with:
```powershell
$env:DISABLE_SQLALCHEMY_CEXT="1"
.venv\Scripts\python -m unittest discover -s tests -p "test_*.py"
```

---

## ⚙️ Advanced CLI Options

| Flag | Description | Default |
|---|---|---|
| `--host` | Bind address | `127.0.0.1` |
| `--port` | Port number | `8000` |
| `--interval` | Telemetry streaming interval in seconds | `3.0` |
| `--no-agent` | Run web server only (for multi-device setups) | Disabled |
| `--no-browser` | Disable auto-opening the browser | Disabled |

Example:
```powershell
.venv\Scripts\python run_web.py --port 8080 --interval 2.0
```
