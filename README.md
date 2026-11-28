# Automated Deployment & Monitoring for a FastAPI Application | Personal Project

**Tech Stack: Python, FastAPI, Docker, GitHub Actions, Prometheus, Grafana**

Containerized services using Docker Compose, built a CI/CD pipeline for testing and deployment, and implemented health checks, rollback procedures, and monitoring dashboards.

The service serves one team notice. A client expects `GET /notice` to return a nonempty `notice` field. The API can remain healthy while a release breaks this contract. That failure drives the rollback exercise.

**Verification.** The [recorded results](docs/verification.md) identify which checks ran locally. The hosted staging job is opt-in. [คู่มือภาษาไทย](LEARNING-PATH.md)

## Run the stack on a Docker host

From the repository root, use Docker with a Linux container engine, Compose v2, Python 3.11+ and free ports 8000, 9090 and 3000. Create the ignored `.env` once. Its password is for this local Grafana instance.

```powershell
python -c "from pathlib import Path; import secrets; Path('.env').open('x').write('GRAFANA_ADMIN_PASSWORD='+secrets.token_urlsafe(32)+'\n')"
docker compose up --build --wait
python -m unittest discover -s tests -v
python scripts/check_monitoring.py
```

Read the [notice](http://127.0.0.1:8000/notice), then compare the [API dashboard](http://127.0.0.1:3000/d/notice-api) with the [scrape health dashboard](http://127.0.0.1:3000/d/notice-scrapes). The checker generates requests so the rate and latency graphs have samples. Run `docker compose down` to free the ports before the next exercise. The ordinary shutdown preserves the monitoring volumes.

![Grafana showing notice request errors during a local failure and recovery](docs/grafana-dashboard.png)

## Follow one release

1. **Build.** GitHub Actions builds one API image identified by the commit SHA. The Dockerfile packages the app and its Python dependencies. Compose starts that image, Prometheus and Grafana on the same private network.
2. **Test.** Five release-state tests cover success, failure and retry. A disposable Compose project then checks the API over HTTP. It deliberately deploys a candidate which returns `message` in place of `notice`. The container passes its readiness check, but the client test fails. The deploy script restores the prior image and runs the HTTP tests again.
3. **Deploy to staging.** Only a successful drill advances the same image to a fresh Compose project on the GitHub-hosted Linux runner. The workflow checks the Docker image ID, the HTTP contract and the commit reported by `/version`. This is temporary staging. The job shuts down the stack and removes its staging volumes after verification.
4. **Observe.** Prometheus scrapes `/metrics` every five seconds. One Grafana dashboard shows user request rate, 5xx percentage, p95 latency and scrape availability. A second shows how long Prometheus takes to collect metrics and how many samples it receives. The final check executes each dashboard query through Grafana.

The [workflow](.github/workflows/release.yml) requires read-only repository access. Its hosted job is skipped while the repository variable `HOSTED_RELEASE_MODE` is unset. If the owner later confirms their billing settings, `manual` enables **Run workflow** on `main`. The value `auto` also enables qualifying pushes to `main`. Editing Markdown or files under `docs/` alone does not trigger a push build. The lab uses an ephemeral GitHub-hosted runner and does not require credentials to access a personal machine. [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)

## Rehearse a rollback locally

On a Docker host, keep the three lab ports free and run these commands. The drill builds the intentionally broken image itself. Check the `rejected` and `restored` tags in the output. The failed test inside this exercise is expected. The drill exits successfully only after it verifies recovery.

```powershell
docker build -t notice-api:local .
python scripts/drill.py
```

For a staging deployment that stays up on your own Docker host, use the same release script as CI. From a clean checkout, build each new commit under its own tag and keep earlier images available for rollback. The commands below use PowerShell and the `.env` created above.

```powershell
$revision = git rev-parse HEAD
docker build --build-arg "NOTICE_RELEASE=$revision" --tag "notice-api:$revision" .
python scripts/release.py "notice-api:$revision" --project notice-lab
python scripts/check_monitoring.py
```

The last verified tag is stored in `.release/current`. A rejected update returns an error even after the previous API passes its tests again. Rollback covers the API image. The single-host service can briefly interrupt requests while replacing the container.

## Read the code

| Question | Source |
| --- | --- |
| What makes the API ready? | [FastAPI routes and metrics](app/main.py) · [HTTP client tests](tests/test_api.py) |
| What runs in each container? | [Dockerfile](Dockerfile) · [Compose services](compose.yaml) |
| What must pass before staging? | [GitHub Actions job](.github/workflows/release.yml) · [Rollback drill](scripts/drill.py) |
| Which version does the deploy script restore? | [Release journal](scripts/release.py) · [Failure tests](tests/release/test_deploy.py) |
| Where do the graphs get their data? | [Scrape configuration](monitoring/prometheus.yml) · [Application dashboard](monitoring/dashboards/notice.json) · [Scrape health dashboard](monitoring/dashboards/scrapes.json) |

## Practice on Windows without a container engine

The native demo exercises the same HTTP tests, release journal and dashboard checks with local processes. In PowerShell, with the three lab ports free, run the following. The first run downloads checksum-verified Windows builds of Prometheus and Grafana. Press Ctrl+C to stop the demo.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/demo.py
```

While the demo is running, edit `app/notice.txt` and run `.\.venv\Scripts\python.exe scripts/pipeline.py` in a second terminal. Compare the release ID at `/version` before and after. [แบบฝึกหัด HTTP](LESSON-01.md)
