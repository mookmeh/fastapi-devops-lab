import os
from pathlib import Path
from time import perf_counter

from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest


app = FastAPI(title="Team Notice API")
NOTICE_FILE = Path(__file__).with_name("notice.txt")
REQUESTS = Counter("notice_requests_total", "User requests to GET /notice", ["status"])
DURATION = Histogram("notice_request_duration_seconds", "Time spent serving GET /notice")


@app.middleware("http")
async def measure_notice(request: Request, call_next):
    if request.method != "GET" or request.url.path != "/notice":
        return await call_next(request)
    started = perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        REQUESTS.labels(str(status)).inc()
        DURATION.observe(perf_counter() - started)


@app.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    return Response(generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})


@app.get("/version")
def version() -> dict[str, str]:
    return {"release": os.environ.get("NOTICE_RELEASE", "development")}


def read_notice() -> str:
    """The notice must contain readable, non-empty UTF-8 text."""
    try:
        notice = NOTICE_FILE.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError) as error:
        raise HTTPException(status_code=503, detail="Notice unavailable") from error
    if not notice:
        raise HTTPException(status_code=503, detail="Notice is empty")
    return notice


@app.get("/notice")
def get_notice() -> dict[str, str]:
    return {"notice": read_notice()}


@app.get("/health/live")
def liveness() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/health/ready")
def readiness() -> dict[str, str]:
    read_notice()
    return {"status": "ready"}
