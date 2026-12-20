# Build context: repository root (needs dataset/ and ml-service/).
# ---------- stage 1: reproducibly train the model from the dataset ----------
FROM python:3.12-slim AS trainer
WORKDIR /build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
COPY ml-service/requirements.txt .
RUN pip install -r requirements.txt
COPY ml-service/airline_ml/ airline_ml/
COPY dataset/train.csv /dataset/train.csv
RUN python -m airline_ml.train --fast --data /dataset/train.csv --out /build/models --reports /build/reports

# ---------- stage 2: slim inference runtime ----------
FROM python:3.12-slim
LABEL org.opencontainers.image.title="airline-ml-service" \
      org.opencontainers.image.description="Flask research engine: RF + confidence flag + SHAP + what-if"
WORKDIR /app
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONUNBUFFERED=1 \
    MODEL_PATH=/app/models/airline_rf_model.joblib
COPY ml-service/requirements.txt .
RUN pip install -r requirements.txt && useradd --create-home --uid 10001 appuser
COPY ml-service/airline_ml/ airline_ml/
COPY ml-service/app.py .
COPY --from=trainer /build/models/ models/
COPY --from=trainer /build/reports/ reports/
USER appuser
EXPOSE 5000
HEALTHCHECK --interval=15s --timeout=5s --start-period=300s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=4).status==200 else 1)"
CMD ["sh", "-c", "gunicorn --bind 0.0.0.0:5000 --workers ${GUNICORN_WORKERS:-2} --timeout 120 --preload 'app:create_app()'"]
