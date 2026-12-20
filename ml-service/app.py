"""Flask inference microservice for the airline satisfaction research model.

It runs on the internal Docker network and is called by the PHP backend.

Endpoints
  GET  /health      liveness + model info
  GET  /model-info  threshold, features, evaluation metadata
  POST /predict     prediction + probabilities + confidence flag   (B)
  POST /explain     prediction + SHAP explanation                  (A + B)
  POST /whatif      {passenger, changes} -> before/after estimate  (C)
  POST /recommend   {passenger, max_step, max_changes} -> ranking  (C)
  POST /analyze     everything above in one call (used by the UI)
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

import joblib
from flask import Flask, jsonify, request
from flask_cors import CORS

from airline_ml.novelty import SatisfactionModel
from airline_ml.preprocessing import InputValidationError

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_MODEL = BASE_DIR / "models" / "airline_rf_model.joblib"

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("ml-service")


def load_model(path: str | os.PathLike | None = None) -> SatisfactionModel:
    model_path = Path(path or os.environ.get("MODEL_PATH", DEFAULT_MODEL))
    log.info("Loading model from %s", model_path)
    return SatisfactionModel.from_bundle(joblib.load(model_path))


def create_app(model: SatisfactionModel | None = None) -> Flask:
    app = Flask(__name__)
    origins = os.environ.get("CORS_ALLOWED_ORIGINS", "*")
    CORS(app, origins=[o.strip() for o in origins.split(",")])
    app.config["MODEL"] = model or load_model()
    if os.environ.get("WARM_EXPLAINER", "1") != "0":
        # Build the SHAP explainer once at start-up; with gunicorn --preload the
        # workers share it, so the first user request is not slowed down.
        _ = app.config["MODEL"].explainer
        log.info("SHAP explainer ready")

    def m() -> SatisfactionModel:
        return app.config["MODEL"]

    def body() -> dict:
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise InputValidationError("Please send a JSON object.")
        return data

    @app.errorhandler(InputValidationError)
    def bad_input(error):
        return jsonify({"error": str(error)}), 400

    @app.get("/")
    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "service": "ml-service",
                        "message": "Airline Satisfaction API is running",
                        "confidence_threshold": m().confidence_threshold})

    @app.get("/model-info")
    def model_info():
        return jsonify(m().info())

    @app.post("/predict")
    def predict():
        return jsonify(m().predict(body()))

    @app.post("/explain")
    def explain():
        data = body()
        top_k = int(request.args.get("top_k", 6))
        result = m().predict(data)
        result["explanation"] = m().explain(data, top_k=top_k)
        return jsonify(result)

    @app.post("/whatif")
    def whatif():
        data = body()
        return jsonify(m().what_if(data.get("passenger"), data.get("changes")))

    @app.post("/recommend")
    def recommend():
        data = body()
        return jsonify(m().recommend(
            data.get("passenger"),
            max_step=int(data.get("max_step", 2)),
            top_n=int(data.get("top_n", 5)),
            max_changes=int(data.get("max_changes", 2)),
        ))

    @app.post("/analyze")
    def analyze():
        data = body()
        passenger = data.get("passenger", data)
        result = m().predict(passenger)
        result["explanation"] = m().explain(passenger, top_k=int(data.get("top_k", 6)))
        result["recommendations"] = m().recommend(
            passenger, max_step=int(data.get("max_step", 2)),
            max_changes=int(data.get("max_changes", 2)),
        )
        return jsonify(result)

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
