from datetime import datetime, timezone
from flask import Flask, g, jsonify, request
from pymongo.errors import PyMongoError
from werkzeug.exceptions import HTTPException
from auth import ROLES, auth, require_role
from config import Config
from database import get_db, is_connected

CATEGORIES = ("Bug", "Suggestion", "Support")

def documents(name, limit=50):
    return list(get_db()[name].find({}, {"_id": 0}).limit(limit))

def create_app():
    if not Config.SECRET_KEY:
        raise RuntimeError("SECRET_KEY is missing. Set it in .env")
    app = Flask(__name__)
    app.config.from_object(Config)
    app.register_blueprint(auth)

    @app.get("/api/health")
    def health():
        ok = is_connected()
        return jsonify(api="ok", database="connected" if ok else "disconnected"), 200 if ok else 503

    @app.get("/api/dashboard")
    @require_role(*ROLES)
    def dashboard():
        return jsonify(
            monthly=documents("climate_summary", 12), readings=documents("readings", 10),
            anomalies=documents("anomalies", 10), predictions=documents("predictions", 5),
        )

    @app.get("/api/alerts")
    @require_role(*ROLES)
    def alerts():
        return jsonify(documents("alerts"))

    @app.post("/api/feedback")
    @require_role(*ROLES)
    def feedback():
        data = request.get_json(silent=True)
        data = data if isinstance(data, dict) else {}
        category = data.get("category")
        subject = str(data.get("subject", "")).strip()
        message = str(data.get("message", "")).strip()
        if category not in CATEGORIES:
            return jsonify(error="Choose a valid category"), 400
        if not 1 <= len(subject) <= 100 or not 10 <= len(message) <= 1000:
            return jsonify(error="Subject: 1-100 characters. Message: 10-1000 characters"), 400
        get_db().feedback.insert_one({
            "username": g.user["username"], "category": category, "subject": subject,
            "message": message, "created_at": datetime.now(timezone.utc),
        })
        return jsonify(ok=True), 201

    @app.errorhandler(PyMongoError)
    def database_error(_error):
        return jsonify(error="Database unavailable"), 503

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error=error.name), error.code

    return app

if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
