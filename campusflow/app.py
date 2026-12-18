import logging
import os
import re
import time
import uuid

from flask import Flask, g, jsonify, render_template, request
from flask_cors import CORS

from api.extensions import limiter
from api.routes import api_bp
from config import (
    CORS_ORIGINS,
    FLASK_ENV,
    FLASK_HOST,
    FLASK_PORT,
    MAX_CONTENT_LENGTH,
    RATE_LIMIT_STORAGE_URL,
    SECRET_KEY,
)
from db.database import init_db


logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

app = Flask(__name__)
app.config["SECRET_KEY"] = SECRET_KEY
app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH
app.config["RATELIMIT_STORAGE_URI"] = RATE_LIMIT_STORAGE_URL
app.config["RATELIMIT_ENABLED"] = FLASK_ENV != "testing"
app.config["SESSION_COOKIE_SECURE"] = FLASK_ENV == "production"
limiter.init_app(app)

CORS(
    app,
    resources={r"/api/*": {"origins": CORS_ORIGINS}},
    supports_credentials=True,
)


@app.before_request
def attach_request_context():
    origin = request.headers.get("Origin")
    if request.method in {"POST", "PUT", "PATCH", "DELETE"} and origin and origin not in CORS_ORIGINS:
        return jsonify({"error": "Request origin is not allowed."}), 403

    supplied_id = request.headers.get("X-Request-ID", "")
    g.request_id = supplied_id if re.fullmatch(r"[A-Za-z0-9._-]{1,64}", supplied_id) else str(uuid.uuid4())
    g.request_started_at = time.perf_counter()


@app.after_request
def log_request(response):
    response.headers["X-Request-ID"] = getattr(g, "request_id", str(uuid.uuid4()))
    started = getattr(g, "request_started_at", None)
    elapsed_ms = (time.perf_counter() - started) * 1000 if started else 0
    app.logger.info(
        "%s %s %s %.1fms request_id=%s",
        request.method,
        request.url_rule.rule if request.url_rule else request.path,
        response.status_code,
        elapsed_ms,
        response.headers["X-Request-ID"],
    )
    return response


@app.errorhandler(413)
def request_too_large(_error):
    return jsonify({"error": "Request body exceeds the configured size limit."}), 413


app.register_blueprint(api_bp, url_prefix="/api")


@app.route("/")
def index():
    return render_template("index.html")


if __name__ == "__main__":
    init_db()
    print(f"[*] CampusFlow running on http://{FLASK_HOST}:{FLASK_PORT}")
    app.run(
        host=FLASK_HOST,
        port=FLASK_PORT,
        debug=FLASK_ENV == "development",
    )
