FROM python:3.11-slim
WORKDIR /srv

COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY app/ app/
ARG NOTICE_RELEASE=development
ENV NOTICE_RELEASE=${NOTICE_RELEASE}
USER 10001:10001
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
