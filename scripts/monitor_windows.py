"""Start the local Prometheus and Grafana distributions on Windows x64."""
import argparse
import hashlib
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import time
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = [
    ("prometheus-3.5.1.windows-amd64", "prometheus.exe",
     "https://github.com/prometheus/prometheus/releases/download/v3.5.1/prometheus-3.5.1.windows-amd64.zip",
     "291a628af293f522114beaf65717d31efcc4a8176da0144f179d5df92160be9a"),
    ("grafana-12.3.3", "bin/grafana.exe",
     "https://dl.grafana.com/grafana/release/12.3.3/grafana_12.3.3_21957728731_windows_amd64.tar.gz",
     "819ad0acc7198950dcfc53f18b1767746593e1051bb1389f5714230340ff0c47"),
]


def binaries(tools):
    tools.mkdir(parents=True, exist_ok=True)
    result = []
    for folder, exe, url, expected in PACKAGES:
        path = tools / folder / exe
        if not path.is_file():
            with tempfile.TemporaryDirectory(dir=tools) as tmp:
                archive = Path(tmp) / url.rsplit("/", 1)[-1]
                print("Downloading", archive.name, flush=True)
                with urlopen(url, timeout=90) as stream, archive.open("wb") as target:
                    shutil.copyfileobj(stream, target)
                with archive.open("rb") as source:
                    if hashlib.file_digest(source, "sha256").hexdigest() != expected:
                        raise ValueError(f"Checksum mismatch for {archive.name}")
                subprocess.run(["tar.exe", "-xf", str(archive), "-C", tmp], check=True)
                (Path(tmp) / folder).rename(tools / folder)
        result.append(path)
    return result


def main(state, tools, stop_file=None):
    prom, grafana = binaries(tools)
    config = state / "monitoring"
    shutil.copytree(ROOT / "monitoring", config, dirs_exist_ok=True)
    for filename, original, replacement in [
        ("prometheus.yml", "api:8000", "127.0.0.1:8000"),
        ("provisioning/datasources/prometheus.yml", "prometheus:9090", "127.0.0.1:9090"),
        ("provisioning/dashboards/provider.yml", "/var/lib/notice-dashboards", (config / "dashboards").as_posix()),
    ]:
        file = config / filename
        file.write_text(file.read_text(encoding="utf-8").replace(original, replacement), encoding="utf-8")
    env = {**os.environ, "GF_AUTH_ANONYMOUS_ENABLED": "true", "GF_AUTH_ANONYMOUS_ORG_ROLE": "Viewer",
           "GF_SERVER_HTTP_ADDR": "127.0.0.1", "GF_PATHS_PROVISIONING": str(config / "provisioning"),
           "GF_ANALYTICS_REPORTING_ENABLED": "false", "GF_PLUGINS_PREINSTALL_DISABLED": "true"}
    for key in ("DATA", "LOGS", "PLUGINS"):
        folder = state / ("grafana-" + key.lower())
        folder.mkdir(exist_ok=True)
        env["GF_PATHS_" + key] = str(folder)
    password = state / "grafana-admin.txt"
    if not password.exists():
        password.write_text(secrets.token_urlsafe(32))
    env["GF_SECURITY_ADMIN_PASSWORD"] = password.read_text().strip()
    procs = []
    try:
        procs.append(subprocess.Popen([prom, "--config.file=" + str(config / "prometheus.yml"),
                                       "--storage.tsdb.path=" + str(state / "prometheus-data"),
                                       "--storage.tsdb.retention.time=7d", "--web.listen-address=127.0.0.1:9090"]))
        procs.append(subprocess.Popen([grafana, "server", "--homepath", grafana.parents[1]], env=env))
        while all(proc.poll() is None for proc in procs):
            if stop_file is not None and stop_file.exists():
                return
            time.sleep(1)
        raise RuntimeError("A monitoring service exited. Check its log above.")
    except KeyboardInterrupt:
        pass
    finally:
        for proc in procs:
            if proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=15)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, default=Path(os.environ.get("NOTICE_STATE", Path.home() / ".notice-lab")) / "monitor")
    parser.add_argument("--tools", type=Path, default=Path.home() / ".notice-lab" / "tools")
    parser.add_argument("--stop-file", type=Path, help="Exit when this file appears")
    args = parser.parse_args()
    main(args.state.resolve(), args.tools.resolve(), args.stop_file)
