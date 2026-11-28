"""Deploy one API image and restore the last verified image on failure."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(*args, **kwargs):
    return subprocess.run(list(args), check=True, text=True, **kwargs)


def deploy(image, state, project, wait):
    compose = ["docker", "compose", "-p", project, "-f", str(ROOT / "compose.yaml")]

    def activate(ref):
        env = {**os.environ, "API_IMAGE": ref}
        run(*compose, "up", "-d", "--no-build", "--wait", "--wait-timeout", str(wait),
            env=env, cwd=ROOT)
        cid = run(*compose, "ps", "-q", "api", env=env, cwd=ROOT, capture_output=True).stdout.strip()
        actual = run("docker", "inspect", "-f", "{{.Image}}", cid, capture_output=True).stdout.strip()
        expected = run("docker", "image", "inspect", "-f", "{{.Id}}", ref, capture_output=True).stdout.strip()
        if actual != expected:
            raise RuntimeError(f"Expected {expected}, running {actual}")
        run(sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v", cwd=ROOT,
            env={**env, "API_BASE_URL": "http://127.0.0.1:8000"})
        print(json.dumps({"verified": ref, "image_id": actual}), flush=True)

    def stop(ref):
        run(*compose, "stop", "api", env={**os.environ, "API_IMAGE": ref}, cwd=ROOT)

    rollout(image, state, activate, stop)


def rollout(candidate, state, activate, stop):
    previous = state / "current"
    pending = state / "pending"

    def recover(ref):
        if previous.exists():
            good = previous.read_text().strip()
            activate(good)
            print(json.dumps({"restored": good, "rejected": ref}), flush=True)
        else:
            stop(ref)
            print("First release failed. API stopped.", flush=True)
        pending.unlink(missing_ok=True)

    if pending.exists():
        recover(pending.read_text().strip())
    # Keep the journal until either the new release or the restored service passes.
    tmp = state / "next.tmp"
    tmp.write_text(candidate)
    os.replace(tmp, pending)
    try:
        activate(candidate)
    except (subprocess.CalledProcessError, RuntimeError):
        recover(candidate)
        raise
    os.replace(pending, previous)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image")
    parser.add_argument("--state", type=Path, default=ROOT / ".release")
    parser.add_argument("--project", default="notice-lab")
    parser.add_argument("--wait", type=int, default=90)
    args = parser.parse_args()
    args.state.mkdir(parents=True, exist_ok=True)
    with (args.state / "lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        deploy(args.image, args.state, args.project, args.wait)


if __name__ == "__main__":
    main()
