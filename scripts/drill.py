"""Run the release gate twice in a disposable Compose project on the lab ports."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[1]


def main():
    run_id = uuid.uuid4().hex[:12]
    project = f"notice-drill-{run_id}"
    good = os.environ.get("API_IMAGE", "notice-api:local")
    bad = f"notice-api:drill-{run_id}"
    env = {**os.environ, "API_IMAGE": good, "GRAFANA_ADMIN_PASSWORD": secrets.token_urlsafe(32)}

    def run(*args, **kwargs):
        return subprocess.run(args, cwd=ROOT, env=env, text=True, check=True, **kwargs)

    with tempfile.TemporaryDirectory() as temp:
        state = Path(temp) / "state"
        release = [sys.executable, "scripts/release.py"]
        options = ["--state", str(state), "--project", project, "--wait", "45"]
        try:
            run(*release, good, *options)
            run(sys.executable, "scripts/check_monitoring.py")
            # Change the response contract while preserving HTTP 200 and readiness.
            run("docker", "build", "-t", bad, "-f", "-", ".",
                input=f"FROM {good}\nCOPY tests/fixtures/bad_notice.py /srv/bad_notice.py\n"
                      'CMD ["python","-m","uvicorn","bad_notice:app","--host","0.0.0.0","--port","8000"]\n')
            result = subprocess.run([*release, bad, *options], cwd=ROOT, env=env,
                                    text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            print(result.stdout, flush=True)
            events = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
            if "Response is missing the notice field" not in result.stdout:
                raise RuntimeError("The broken image did not reach the expected HTTP contract failure")
            if (result.returncode == 0 or {"restored": good, "rejected": bad} not in events
                    or (state / "pending").exists() or (state / "current").read_text() != good):
                raise RuntimeError("Expected the candidate to be rejected and the previous release restored")
            run(sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v")
            print("Rollback drill passed.", flush=True)
        finally:
            run("docker", "compose", "-p", project, "-f", "compose.yaml", "down", "--volumes")
            subprocess.run(["docker", "image", "rm", bad], cwd=ROOT, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    main()
