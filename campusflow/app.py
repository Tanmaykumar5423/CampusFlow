import os

from flask import Flask, render_template
from flask_cors import CORS

from api.routes import api_bp
from config import CORS_ORIGINS, FLASK_ENV, FLASK_HOST, FLASK_PORT, SECRET_KEY
from db.database import init_db

app = Flask(__name__)
app.config["SECRET_KEY"] = SECRET_KEY
app.config["SESSION_COOKIE_SECURE"] = FLASK_ENV == "production"
CORS(
    app,
    resources={r"/api/*": {"origins": CORS_ORIGINS}},
    supports_credentials=True,
)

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
