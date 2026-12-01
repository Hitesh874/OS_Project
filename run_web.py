"""
AI-OS Doctor - Unified Web Application Launcher
Starts the FastAPI Backend, AI Diagnosis Engine, SQLite Database,
Embedded Web Dashboard, and Local OS Monitoring Agent simultaneously.
"""

import os
import sys
import time
import threading
import webbrowser
import argparse

# Force pure-Python SQLAlchemy to avoid Windows Application Control policy blocking Cython DLLs
os.environ["DISABLE_SQLALCHEMY_CEXT"] = "1"

# Ensure project root is on sys.path
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


def run_agent_worker(interval: float = 3.0):
    """Background worker collecting and transmitting local OS telemetry to the web backend."""
    from agent.agent import OSMonitoringAgent
    from agent.config import AgentConfig

    # Give the web server 1.5 seconds to bind
    time.sleep(1.5)
    config = AgentConfig()
    config.interval = interval
    agent = OSMonitoringAgent(config)
    print("\n[+] Background OS Telemetry Agent activated. Streaming live metrics...\n")
    agent.run()


def main():
    parser = argparse.ArgumentParser(description="AI-OS Doctor Web Application Launcher")
    parser.add_argument("--host", default="127.0.0.1", help="Host address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Port (default: 8000)")
    parser.add_argument("--no-agent", action="store_true", help="Run web backend without local telemetry agent")
    parser.add_argument("--no-browser", action="store_true", help="Do not open web browser automatically")
    parser.add_argument("--interval", type=float, default=3.0, help="Agent telemetry interval in seconds (default: 3.0)")
    args = parser.parse_args()

    print("=" * 80)
    print("      🏥 AI-OS DOCTOR - AUTONOMOUS OS MONITORING & SELF-RECOVERY")
    print("=" * 80)
    print(f"  Web Dashboard : http://{args.host}:{args.port}/dashboard")
    print(f"  API Docs (UI) : http://{args.host}:{args.port}/docs")
    print(f"  Agent Status  : {'Disabled (--no-agent)' if args.no_agent else f'Enabled (Streaming every {args.interval}s)'}")
    print("=" * 80)

    # 1. Initialize SQLite Database Tables
    try:
        from backend.app.database.session import init_db
        init_db()
        print("[+] SQLite database schema ready.")
    except Exception as e:
        print(f"[-] Database warning: {e}")

    # 2. Launch background monitoring agent if requested
    if not args.no_agent:
        agent_thread = threading.Thread(
            target=run_agent_worker,
            args=(args.interval,),
            daemon=True,
            name="AgentWorkerThread",
        )
        agent_thread.start()

    # 3. Optionally open web browser
    if not args.no_browser:
        def open_browser():
            time.sleep(2.0)
            webbrowser.open(f"http://{args.host}:{args.port}/dashboard")
        threading.Thread(target=open_browser, daemon=True).start()

    # 4. Start Uvicorn ASGI Web Server
    import uvicorn
    from backend.app.main import app

    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()

