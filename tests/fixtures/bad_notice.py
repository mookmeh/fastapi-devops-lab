"""Disposable contract regression used by the rollback drill."""
from fastapi import FastAPI

from app.main import liveness, metrics, read_notice, readiness

app = FastAPI()
app.get("/health/live")(liveness)
app.get("/health/ready")(readiness)
app.get("/metrics")(metrics)


@app.get("/notice")
def changed_contract():
    return {"message": read_notice()}
