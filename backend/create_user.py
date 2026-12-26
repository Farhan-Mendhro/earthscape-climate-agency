from getpass import getpass
from pymongo.errors import DuplicateKeyError, PyMongoError
from werkzeug.security import generate_password_hash
from auth import ROLES
from database import get_db

def main():
    username = input("Username: ").strip().lower()
    email = input("Email: ").strip().lower()
    role = input("Role (admin/analyst): ").strip().lower()
    password = getpass("Password (8+ characters): ")
    if not username or "@" not in email or role not in ROLES:
        raise SystemExit("Invalid username, email or role")
    if len(password) < 8 or password != getpass("Confirm password: "):
        raise SystemExit("Password is too short or does not match")
    try:
        users = get_db().users
        users.create_index("username", unique=True)
        users.create_index("email", unique=True)
        users.insert_one({"username": username, "email": email, "role": role,
                          "password_hash": generate_password_hash(password)})
    except DuplicateKeyError:
        raise SystemExit("Username or email already exists")
    except PyMongoError:
        raise SystemExit("Cannot reach MongoDB")
    print("User created")

if __name__ == "__main__":
    main()
