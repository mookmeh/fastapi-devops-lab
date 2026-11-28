"""Run the native Windows release pipeline from a local terminal."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    for title, args in [
        ("Release state tests", ["-m", "unittest", "discover", "-s", "tests/release", "-v"]),
        ("Deploy and reject a broken candidate in isolation", ["scripts/local.py", "drill"]),
        ("Publish the verified application to the local host", ["scripts/local.py", "deploy"]),
        ("Verify live dashboard queries", ["scripts/check_monitoring.py"]),
    ]:
        print(title, flush=True)
        subprocess.run([sys.executable, *args], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
