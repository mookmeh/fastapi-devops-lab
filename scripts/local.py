"""Release FastAPI on a local Python host. Both the runner and host use the same state directory."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from urllib.error import URLError
from urllib.request import urlopen
from uuid import uuid4

from release import ROOT, rollout


def atomic_write(path, content):
    temporary = path.with_name(f".{uuid4().hex}.tmp")
    temporary.write_text(content, encoding="utf-8")
    os.replace(temporary, path)


def snapshot(source, state):
    releases = state / "releases"
    releases.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    with tempfile.TemporaryDirectory(dir=releases) as temp:
        stage = Path(temp) / "bundle"
        app = stage / "app"
        app.mkdir(parents=True)
        for file in sorted(source.glob("*")):
            if file.suffix not in {".py", ".txt"} or not file.is_file():
                continue
            data = file.read_bytes()
            digest.update(file.name.encode() + b"\x00" + hashlib.sha256(data).digest())
            (app / file.name).write_bytes(data)
        if not (app / "main.py").exists():
            raise ValueError("Application source needs main.py")
        ref = digest.hexdigest()
        try:
            stage.rename(releases / ref)
        except OSError:
            if not (releases / ref).is_dir():
                raise
    return ref


def submit(source, state):
    ref = snapshot(source, state)
    queue = state / "queue"
    queue.mkdir(exist_ok=True)
    key = f"{time.time_ns()}-{uuid4().hex}"
    response = queue / (key + ".result")
    atomic_write(queue / (key + ".request"), ref)
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        if response.exists():
            result = json.loads(response.read_text())
            response.unlink()
            return result
        time.sleep(.2)
    raise RuntimeError(f"No reply for {key}. Check the host log and its state directory.")


def serve(state, port, stop_file=None):
    state.mkdir(parents=True, exist_ok=True)
    queue = state / "queue"
    queue.mkdir(exist_ok=True)
    proc = None
    base = f"http://127.0.0.1:{port}"

    def stop(_ref=None):
        nonlocal proc
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        proc = None

    def activate(ref):
        nonlocal proc
        if not re.fullmatch(r"[0-9a-f]{64}", ref):
            raise RuntimeError("Invalid release ID")
        directory = state / "releases" / ref
        if not directory.is_dir():
            raise RuntimeError("Missing release " + ref)
        stop()
        env = {**os.environ, "NOTICE_RELEASE": ref, "PYTHONDONTWRITEBYTECODE": "1"}
        proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app",
                                 "--host", "127.0.0.1", "--port", str(port)], cwd=directory, env=env)
        deadline = time.monotonic() + 30
        while proc.poll() is None and time.monotonic() < deadline:
            try:
                with urlopen(base + "/version", timeout=1) as response:
                    if json.load(response)["release"] == ref:
                        break
            except (URLError, TimeoutError, KeyError, ValueError):
                pass
            time.sleep(.2)
        else:
            raise RuntimeError("Candidate failed startup or version verification")
        subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
                       cwd=ROOT, env={**env, "API_BASE_URL": base}, check=True)

    # The host owns every process it stops. Only one host may consume this queue.
    lock = (state / "host.lock").open("a+b")
    try:
        if os.name == "nt":
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        current = state / "current"
        pending = state / "pending"
        if current.exists():
            activate(current.read_text().strip())
        pending.unlink(missing_ok=True)
        print(f"Local release host listening for requests in {queue}", flush=True)
        while stop_file is None or not stop_file.exists():
            for request in sorted(queue.glob("*.request")):
                ref = request.read_text().strip()
                try:
                    rollout(ref, state, activate, stop)
                    result = {"status": "deployed", "requested": ref, "current": ref}
                except (RuntimeError, subprocess.CalledProcessError) as error:
                    result = {"status": "rejected", "requested": ref, "reason": str(error),
                              "current": current.read_text().strip() if current.exists() else None,
                              "recovery_verified": current.exists() and not pending.exists()}
                atomic_write(request.with_suffix(".result"), json.dumps(result))
                request.unlink()
            time.sleep(.2)
    finally:
        stop()
        lock.close()


def drill():
    with tempfile.TemporaryDirectory() as temp:
        state = Path(temp) / "state"
        with socket.socket() as socket_:
            socket_.bind(("127.0.0.1", 0))
            port = socket_.getsockname()[1]
        # A stop file lets the test host cleanly shut down its child on Windows.
        host = subprocess.Popen([sys.executable, __file__, "serve", "--state", str(state), "--port", str(port),
                                 "--stop-file", str(Path(temp) / "stop")])
        try:
            good = submit(ROOT / "app", state)
            if good["status"] != "deployed":
                raise RuntimeError(good)
            bad_source = Path(temp) / "bad"
            shutil.copytree(ROOT / "app", bad_source)
            code = bad_source / "main.py"
            original = code.read_text(encoding="utf-8")
            old = 'return {"notice": read_notice()}'
            if original.count(old) != 1:
                raise RuntimeError("Update the contract regression fixture for the current API")
            code.write_text(original.replace(old, 'return {"message": read_notice()}'), encoding="utf-8")
            bad = submit(bad_source, state)
            if bad["status"] != "rejected" or not bad.get("recovery_verified") or bad["current"] != good["current"]:
                raise RuntimeError(bad)
            with urlopen(f"http://127.0.0.1:{port}/version", timeout=3) as res:
                if json.load(res)["release"] != good["current"]:
                    raise RuntimeError("Wrong release after rollback")
            print(json.dumps({"good": good, "rejected": bad}, indent=2), flush=True)
        finally:
            (Path(temp) / "stop").touch()
            host.wait(timeout=75)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["serve", "deploy", "drill"])
    parser.add_argument("--state", type=Path, default=Path(os.environ.get("NOTICE_STATE", Path.home() / ".notice-lab")))
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--stop-file", type=Path, help="Exit when this file appears")
    args = parser.parse_args()
    if args.command == "serve":
        serve(args.state.resolve(), args.port, args.stop_file)
    elif args.command == "deploy":
        outcome = submit(ROOT / "app", args.state.resolve())
        print(json.dumps(outcome, indent=2))
        if outcome["status"] != "deployed":
            sys.exit(1)
    else:
        drill()
