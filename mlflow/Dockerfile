FROM python:3.11-slim

RUN pip install --no-cache-dir "mlflow>=2.14.0" "psycopg2-binary>=2.9.9"

RUN mkdir -p /mlflow/artifacts

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=10s --retries=5 --start-period=20s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:5000/health')" || exit 1

CMD ["sh", "-c", "mlflow server --host 0.0.0.0 --port 5000 --backend-store-uri \"${MLFLOW_BACKEND_STORE_URI}\" --default-artifact-root /mlflow/artifacts"]
