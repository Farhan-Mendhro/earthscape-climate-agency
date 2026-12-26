from functools import wraps
from bson import ObjectId
from flask import Blueprint, g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash
from database import get_db

auth = Blueprint("auth", __name__, url_prefix="/api/auth")
ROLES = ("admin", "analyst")
DUMMY_HASH = generate_password_hash("unused")  # same work for unknown users

def public_user(user):
    return {"username": user["username"], "role": user["role"]}

def require_role(*roles):
    """Central role check. Future admin-only routes use require_role("admin")."""
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            user_id = session.get("user_id")
            user = get_db().users.find_one({"_id": ObjectId(user_id)}) if user_id else None
            if not user:
                return jsonify(error="Sign in required"), 401
            if user["role"] not in roles:
                return jsonify(error="Not allowed"), 403
            g.user = user
            return view(*args, **kwargs)
        return wrapper
    return decorator

@auth.post("/login")
def login():
    data = request.get_json(silent=True)
    data = data if isinstance(data, dict) else {}
    name, password = data.get("username"), data.get("password")
    if not isinstance(name, str) or not isinstance(password, str) or not name or not password:
        return jsonify(error="Username and password are required"), 400
    name = name.strip().lower()
    user = get_db().users.find_one({"$or": [{"username": name}, {"email": name}]})
    valid = check_password_hash(user["password_hash"] if user else DUMMY_HASH, password)
    if not user or not valid:
        return jsonify(error="Invalid credentials"), 401
    session.clear()
    session.permanent = True
    session["user_id"] = str(user["_id"])
    return jsonify(public_user(user))

@auth.post("/logout")
def logout():
    session.clear()
    return jsonify(ok=True)

@auth.get("/me")
@require_role(*ROLES)
def me():
    return jsonify(public_user(g.user))
