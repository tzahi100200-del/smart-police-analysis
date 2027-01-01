"""python start.py = dashboard, python start.py test = checks. Starts Ollama first if it is not running."""
import os, shutil, subprocess, sys, time, urllib.request
from pathlib import Path

os.chdir(Path(__file__).parent)
VENV = Path(".venv/Scripts/python.exe").absolute()
PYTHON = str(VENV) if VENV.exists() else sys.executable  # works whichever interpreter VS Code picked
os.environ["PYTHONUTF8"] = "1"


def ollama_up() -> bool:
    try:
        urllib.request.urlopen("http://127.0.0.1:11434/api/version", timeout=3)
        return True
    except OSError:
        return False


if not ollama_up():
    exe = shutil.which("ollama") or str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Ollama/ollama.exe")
    print("Starting Ollama...", flush=True)
    try:
        subprocess.Popen([exe, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        for _ in range(20):
            if ollama_up():
                break
            time.sleep(1)
    except OSError as e:
        print(f"Could not start Ollama: {e}", flush=True)

if "test" in sys.argv[1:]:
    cmd = [PYTHON, "selftest.py"]
else:
    cmd = [PYTHON, "-m", "streamlit", "run", "app.py", "--server.address", "localhost"]
try:
    sys.exit(subprocess.call(cmd))
except KeyboardInterrupt:
    pass
