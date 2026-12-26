import os, sys, unittest
from unittest.mock import patch
from bson import ObjectId
from pymongo.errors import ServerSelectionTimeoutError
from werkzeug.security import generate_password_hash

os.environ["SECRET_KEY"] = "test-only"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
from app import create_app

USER = {"_id": ObjectId(), "username": "tester", "role": "analyst",
        "password_hash": generate_password_hash("test-password")}

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    def test_health_without_database(self):
        with patch("app.is_connected", return_value=False):
            self.assertEqual(self.client.get("/api/health").status_code, 503)

    def test_protected_routes(self):
        for path in ("/api/dashboard", "/api/alerts", "/api/auth/me"):
            self.assertEqual(self.client.get(path).status_code, 401)

    def test_login_database_down(self):
        with patch("auth.get_db", side_effect=ServerSelectionTimeoutError()):
            reply = self.client.post("/api/auth/login", json={"username": "a", "password": "b"})
        self.assertEqual(reply.status_code, 503)

    def test_login_feedback_logout(self):
        with patch("auth.get_db") as users, patch("app.get_db") as data:
            users.return_value.users.find_one.return_value = USER
            bad = self.client.post("/api/auth/login", json={"username": "tester", "password": "no"})
            self.assertEqual(bad.status_code, 401)
            good = self.client.post("/api/auth/login", json={"username": "tester", "password": "test-password"})
            self.assertNotIn("password_hash", good.json)
            self.assertEqual(self.client.post("/api/feedback", json={}).status_code, 400)
            body = {"category": "Bug", "subject": "Chart", "message": "The chart is empty"}
            self.assertEqual(self.client.post("/api/feedback", json=body).status_code, 201)
            data.return_value.feedback.insert_one.assert_called_once()
            self.client.post("/api/auth/logout")
            self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

if __name__ == "__main__":
    unittest.main()
