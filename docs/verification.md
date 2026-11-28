# Release verification

## Docker and GitHub Actions implementation, 28 November 2026

| Check | Observed result |
| --- | --- |
| Compose configuration | Docker Compose validated the local build configuration and resolved the staging configuration to `api`, `prometheus` and `grafana`. |
| Workflow validation | actionlint 1.7.12 accepted the active [release workflow](../.github/workflows/release.yml). |
| Release decisions | All five tests passed locally. They use a simulated Docker command interface to cover failure and interruption cases. |
| Real application and monitoring | On Windows, the native demo rejected the broken HTTP response and tested the restored service. Grafana returned numeric values for all six panels on both provisioned dashboards. At one sample, scrape availability was 1 and the scrape collected 30 samples. |
| Docker runtime | The installed Docker Desktop Linux engine returned HTTP 500 for its server version. The container build, Compose deployment and container rollback drill are pending runtime verification. |
| Hosted staging | Hosted execution is opt-in and was left off. There is no hosted run result for this implementation. |

With access to a Linux Docker engine, the [README](../README.md) gives the local build, rollback drill and staging verification commands. For a hosted run, the workflow records the tested commit and staging containers in the job summary after both dashboard checks pass.

## Native Windows run, 27 November 2026

The Windows demo ran end to end on 27 November 2026 using FastAPI/Uvicorn, Prometheus 3.5.1 and Grafana OSS 12.3.3. The Python release host and monitoring services listened on loopback.

| Experiment | Observation |
| --- | --- |
| Valid release | Liveness, readiness and the notice response contract passed over real HTTP. |
| Broken candidate | A candidate returned the notice under `message`. Both health endpoints returned 200, and the user-facing smoke test failed on the missing `notice` key. |
| Automatic recovery | The host restarted the prior snapshot, the three HTTP tests passed again, and `/version` identified the same release that passed before the failure. |
| Monitoring failure drill | On an isolated copy of the service, removing the notice file produced 50 HTTP 503 responses. Liveness still returned 200. A Grafana query measured a 61.48% error rate at one instant over its rolling one-minute window. After the notice was restored, calls returned 200. |
| Dashboard integration | All four panel queries returned finite values through the provisioned Grafana data source. The user request rate was positive and Prometheus reported a successful scrape. |
| Release state tests | Five automated cases passed, covering successful activation, first-release failure, rejected updates, interrupted updates and recovery retries. |

In the rollback run, the verified release was `55e0d06eb171608c179cb277ac435d7e6468288239d933c6c9d67d03f7d0339a`. The rejected candidate was `61cc0264a268c955129a955fdb413d93e349fca461b2e77c8105c92c36768d32`. The monitoring failure drill was a separate experiment.

![Live Grafana dashboard showing user errors rising while Prometheus could still scrape the API](grafana-dashboard.png)

Reproduce from the repository root with `.\.venv\Scripts\python.exe scripts/demo.py`. For the isolated release and rollback check alone, use `.\.venv\Scripts\python.exe scripts/local.py drill`. The optional Docker Compose file passed configuration validation; the runtime results above are from native Windows processes.
