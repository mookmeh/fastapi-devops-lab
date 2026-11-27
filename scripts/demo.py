"""Run the Windows demo, including its release pipeline, until Ctrl+C."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tools", type=Path, help="Existing local Prometheus/Grafana distribution directory")
    parser.add_argument("--stop-file", type=Path, help="Stop the demo when this file appears")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        stop = Path(temp) / "stop"
        env = {**os.environ, "NO_PROXY": "127.0.0.1,localhost"}
        monitor = [sys.executable, "scripts/monitor_windows.py", "--stop-file", str(stop)]
        if args.tools:
            monitor.extend(["--tools", str(args.tools.resolve())])
        processes = []
        try:
            # Complete the first download before starting the time-limited monitoring gate.
            from monitor_windows import binaries
            binaries(args.tools.resolve() if args.tools else Path.home() / ".notice-lab" / "tools")
            processes.append(subprocess.Popen(monitor, cwd=ROOT, env=env))
            processes.append(subprocess.Popen([sys.executable, "scripts/local.py", "serve", "--stop-file", str(stop)],
                                              cwd=ROOT, env=env))
            subprocess.run([sys.executable, "scripts/pipeline.py"], cwd=ROOT, env=env, check=True)
            print("Dashboard: http://127.0.0.1:3000/d/notice-api | API: http://127.0.0.1:8000/notice", flush=True)
            print("Press Ctrl+C to stop the local services.", flush=True)
            while all(proc.poll() is None for proc in processes):
                if args.stop_file and args.stop_file.exists():
                    return
                time.sleep(1)
            raise RuntimeError("One of the local services exited")
        except KeyboardInterrupt:
            pass
        finally:
            stop.touch()
            for proc in processes:
                proc.wait(timeout=90)


if __name__ == "__main__":
    main()
