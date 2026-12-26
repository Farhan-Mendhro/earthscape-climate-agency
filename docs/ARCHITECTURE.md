# Architecture
    Browser (React) -> fetch /api -> Vite proxy -> Flask :5000 -> PyMongo -> MongoDB

- Login: Flask checks the password hash and sets a signed, HttpOnly session cookie.
- Each protected request reads the user again and checks the role.
- Without a session, the Vite dev server shows sample data. A production build redirects to login.
