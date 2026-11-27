# Automated Deployment & Monitoring for a FastAPI Application

A local release pipeline for a team notice API. A deliberately broken release returns HTTP 200 and passes readiness, yet changes the JSON field its clients depend on. The pipeline catches the regression, restores the last verified release and checks it over HTTP.

**Runtime** — Python, FastAPI, Uvicorn, Prometheus and Grafana OSS. Windows runs the verified release pipeline. Docker Compose is also provided for Linux containers. Application releases, monitoring data and credentials stay on the host. [Verification results](docs/verification.md) · [คู่มือภาษาไทย](LEARNING-PATH.md)

![Grafana dashboard during a local notice-service failure and recovery](docs/grafana-dashboard.png)

## Run the end-to-end demo on Windows x64

From the repository root in PowerShell, use Python 3.11+ and free ports 8000, 9090 and 3000. The first run downloads the pinned Windows builds of Prometheus and Grafana, verifies their SHA-256 checksums and unpacks them in your user directory.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/demo.py
```

Open the [notice](http://127.0.0.1:8000/notice), [current release ID](http://127.0.0.1:8000/version) or [Grafana dashboard](http://127.0.0.1:3000/d/notice-api). The terminal reports the rejected release, the restored release ID and a live value for each dashboard panel. Leave it open to explore and press Ctrl+C to stop the services. Subsequent runs only need the last command. Local state defaults to `~/.notice-lab`. The dashboard supports anonymous viewing on loopback.

## Follow a release

1. **Package.** The publisher snapshots the application's Python and text files in a directory identified by a SHA-256 content digest. Python dependencies belong to the host environment and are pinned in `requirements.txt`.
2. **Test.** The pipeline runs five release-state tests and a disposable real HTTP deployment. The drill deploys a good version, changes a JSON field in a copied candidate, checks that the candidate is rejected and verifies the restored release using `/version`.
3. **Deploy.** The publisher submits the application to the local host's file queue. One host holds a lock and consumes the requests serially. It starts Uvicorn from the selected snapshot and checks the release ID, liveness, readiness and notice contract before marking the snapshot current. A single-host restart briefly interrupts traffic. If the first release fails, the API stops. For a later failure the host restarts and tests the previous release.
4. **Observe.** Prometheus scrapes every five seconds. Grafana displays request rate, 5xx percentage, p95 latency and scrape availability. The pipeline generates traffic and executes all four panel queries through the provisioned Grafana data source.

To release a change, keep the demo running, edit `app/notice.txt` and run the same pipeline in a second terminal. Compare `/version` and `/notice` before and after.

```powershell
.\.venv\Scripts\python.exe scripts/pipeline.py
```

The queue publisher and release host must use the same `NOTICE_STATE` directory. A request that times out may still be queued; inspect the release host log and `/version` before retrying. After a host restart, the service loads its last verified snapshot.

## Repository and automation

GitHub stores the source code and verification evidence in a private repository. The owner starts the pipeline locally with `scripts/pipeline.py`. An [inactive GitHub Actions example](examples/github-actions/local-release.yml) shows how the same script could be invoked by a self-hosted Windows runner. The example sits outside GitHub's workflow directory. Pushing to this repository does not execute code on the owner's machine or allocate a hosted runner. [GitHub Free](https://docs.github.com/en/get-started/learning-about-github/githubs-plans)

## Linux container path

With Docker Engine and Compose available, use the checked-in Compose files instead of starting the Windows services. Use a shell in the repository root. Create a local `.env` with a new random Grafana password once.

```powershell
python -c "from pathlib import Path; import secrets; Path('.env').open('x').write('GRAFANA_ADMIN_PASSWORD='+secrets.token_urlsafe(32)+'\n')"
docker compose up --build --wait
python -m unittest discover -s tests -v
python scripts/check_monitoring.py
docker compose down
```

To exercise the container-specific rollback path, run `docker build -t notice-api:local .` followed by `python scripts/drill.py` with the three ports available. Each disposable drill project has its own volumes. Docker verifies the image ID as well as the HTTP response. The native Windows path runs the same release-journal logic and HTTP contract.

## Code and evidence

| Component | Implementation |
| --- | --- |
| API, health endpoints, release ID, metrics | [FastAPI application](app/main.py) |
| End-to-end pipeline | [Locally executed pipeline](scripts/pipeline.py) · [Actions example](examples/github-actions/local-release.yml) |
| Native packaging and host | [Local releases](scripts/local.py) |
| Rollback and failure cases | [Release journal](scripts/release.py) · [Release tests](tests/release/test_deploy.py) · [HTTP smoke tests](tests/test_api.py) |
| Monitoring | [Prometheus scrape config](monitoring/prometheus.yml) · [Grafana dashboard JSON](monitoring/dashboards/notice.json) · [Live panel checks](scripts/check_monitoring.py) |
| Walkthrough | [คู่มือภาษาไทย](LEARNING-PATH.md) · [First HTTP lab](LESSON-01.md) |
