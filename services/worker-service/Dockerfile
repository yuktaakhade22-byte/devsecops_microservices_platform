# python 3.12 slim — digest also in config/image-digests.env (PYTHON_IMAGE)
ARG PYTHON_IMAGE=python@sha256:139b4d7d7a59d354cc889099e972f4b3e1652b71ee03209024e74c76660d8ac7

FROM ${PYTHON_IMAGE} AS deps
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM ${PYTHON_IMAGE}
RUN useradd --uid 10001 --system --no-create-home --shell /usr/sbin/nologin appuser
COPY --from=deps /install /usr/local
WORKDIR /app
ENV PYTHONPATH=/app PYTHONUNBUFFERED=1
COPY --chown=10001:10001 shared /app/shared
COPY --chown=10001:10001 services/worker-service/main.py /app/services/worker-service/main.py
USER 10001
EXPOSE 8002
HEALTHCHECK --interval=30s --timeout=3s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8002/health/live', timeout=2)"
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8002", "--app-dir", "/app/services/worker-service"]