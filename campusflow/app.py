from flask import Flask, render_template
from flask_cors import CORS
from api.routes import api_bp
from db.database import init_db
from config import FLASK_PORT, SECRET_KEY

app = Flask(__name__)
app.config["SECRET_KEY"] = SECRET_KEY
CORS(app)

app.register_blueprint(api_bp, url_prefix="/api")

@app.route("/")
def index():
    return render_template("index.html")

if __name__ == "__main__":
    init_db()
    print(f"[*] CampusFlow running on http://localhost:{FLASK_PORT}")
    app.run(host="0.0.0.0", port=FLASK_PORT, debug=True)
