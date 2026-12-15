FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS runtime
RUN apt-get update -qq && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --only-binary=:all: -r /tmp/requirements.txt && pip check
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=8
WORKDIR /app
USER 10001

FROM runtime AS service
COPY api.py example.json smoke.py protocol.json ./
COPY warehouse/live_*.sql ./warehouse/
COPY evidence/refit.json evidence/score.json evidence/confirm.json ./evidence/
COPY ui/ ./ui/
COPY review/support.json ./review/
COPY estimator/*.py ./estimator/
ENV OMP_NUM_THREADS=1
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
