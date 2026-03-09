from pathlib import Path
import subprocess
import sys

if __name__ == "__main__":
    cmd = [sys.executable, "-m", "src.main", "--root", str(Path(__file__).resolve().parents[1]), "--smoke-test"]
    raise SystemExit(subprocess.call(cmd))
