# One Dockerfile for auth, api, and worker. Base digest: config/image-digests.env (PYTHON_IMAGE).
#
#   docker build -f services/Dockerfile --build-arg APP=api-service --build-arg PORT=8000 -t platform-api:local .

ARG PYTHON_IMAGE=python@sha256:139b4d7d7a59d354cc889099e972f4b3e1652b71ee03209024e74c76660d8ac7
ARG APP=api-service
ARG PORT=8000
ARG HEALTH_START=10s

FROM ${PYTHON_IMAGE} AS deps
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM ${PYTHON_IMAGE}
ARG APP
ARG PORT
ARG HEALTH_START
RUN useradd --uid 10001 --system --no-create-home --shell /usr/sbin/nologin appuser
COPY --from=deps /install /usr/local
WORKDIR /app
ENV PYTHONPATH=/app \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    APP_DIR=/app/services/${APP} \
    APP_PORT=${PORT}
COPY --chown=10001:10001 shared /app/shared
COPY --chown=10001:10001 services/${APP}/main.py /app/services/${APP}/main.py
USER 10001
EXPOSE ${PORT}
HEALTHCHECK --interval=30s --timeout=3s --start-period=${HEALTH_START} --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ['APP_PORT']+'/health/live', timeout=2)"
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port \"$APP_PORT\" --app-dir \"$APP_DIR\""]