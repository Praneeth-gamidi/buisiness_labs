"""One-command local runner for Task 1 (API + Streamlit), Task 2 (Next.js), and Task 3 (API + UI)."""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load_dotenv_file() -> dict[str, str]:
    env = os.environ.copy()
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            k, v = stripped.split("=", 1)
            env.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    env.setdefault("BRAIN_API_URL", "http://localhost:8001")
    env.setdefault("BRAIN_API_KEY", "dev-key")
    return env


def main() -> None:
    env = load_dotenv_file()
    t1_python = ROOT / "task1-brain" / ".venv" / "Scripts" / "python.exe"
    t3_python = ROOT / "task3-scope" / ".venv" / "Scripts" / "python.exe"
    if not t1_python.exists():
        t1_python = Path(sys.executable)
    if not t3_python.exists():
        t3_python = Path(sys.executable)

    npm_cmd = "npm.cmd" if os.name == "nt" else "npm"

    t1_env = {**env, "PYTHONPATH": str(ROOT / "task1-brain" / "src")}
    t3_env = {**env, "PYTHONPATH": str(ROOT / "task3-scope" / "src")}

    procs: list[tuple[str, subprocess.Popen[bytes]]] = []
    try:
        print("Starting Task 1 Brain API on http://localhost:8001 ...")
        procs.append((
            "task1-api",
            subprocess.Popen(
                [str(t1_python), "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"],
                cwd=ROOT / "task1-brain",
                env=t1_env,
            ),
        ))
        time.sleep(1.5)

        print("Starting Task 1 Streamlit UI on http://localhost:8501 ...")
        procs.append((
            "task1-ui",
            subprocess.Popen(
                [str(t1_python), "-m", "streamlit", "run", "src/screens/chat.py", "--server.port=8501", "--server.headless=true"],
                cwd=ROOT / "task1-brain",
                env=t1_env,
            ),
        ))

        print("Starting Task 2 Inbox Agent (Next.js) on http://localhost:3000 ...")
        procs.append((
            "task2-inbox",
            subprocess.Popen(
                [npm_cmd, "run", "dev"],
                cwd=ROOT / "task2-inbox",
                env=env,
            ),
        ))

        print("Starting Task 3 Scope API & UI on http://localhost:8002/ui ...")
        procs.append((
            "task3-scope",
            subprocess.Popen(
                [str(t3_python), "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8002"],
                cwd=ROOT / "task3-scope",
                env=t3_env,
            ),
        ))

        print("\nAll services launched:")
        print("  - Task 1 Brain API:  http://localhost:8001/docs")
        print("  - Task 1 Chat UI:    http://localhost:8501")
        print("  - Task 2 Inbox UI:   http://localhost:3000")
        print("  - Task 3 Scope UI:   http://localhost:8002/ui")
        print("Press Ctrl+C to stop all services.\n")

        while True:
            time.sleep(1)
            for name, proc in procs:
                code = proc.poll()
                if code is not None:
                    print(f"Service {name} exited with code {code}.")
                    raise KeyboardInterrupt
    except KeyboardInterrupt:
        print("\nStopping all services...")
        for _, proc in procs:
            if proc.poll() is None:
                proc.terminate()
        for _, proc in procs:
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.default_int_handler)
    main()
