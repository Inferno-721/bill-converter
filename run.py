"""
Single entry point to start the Bill Converter (API + UI).

Usage:
    python run.py          # starts both backend and frontend
    python run.py api      # starts only the FastAPI backend
    python run.py ui       # starts only the Streamlit frontend
"""
import subprocess
import sys
import os
import time

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))


def start_api():
    return subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.api:app", "--reload", "--port", "8000"],
        cwd=PROJECT_ROOT,
    )


def start_ui():
    return subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", "frontend/app.py", "--server.port", "8001"],
        cwd=PROJECT_ROOT,
    )


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "both"

    procs = []
    try:
        if mode in ("both", "api"):
            print("Starting Backend API on http://localhost:8000 ...")
            procs.append(start_api())
            time.sleep(2)

        if mode in ("both", "ui"):
            print("Starting Frontend UI  on http://localhost:8001 ...")
            procs.append(start_ui())

        for p in procs:
            p.wait()

    except KeyboardInterrupt:
        print("\nShutting down...")
        for p in procs:
            p.terminate()


if __name__ == "__main__":
    main()
