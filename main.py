import os
import hashlib
import hmac
import secrets
import datetime
from typing import Optional

import jwt
import pymysql
from pymysql.cursors import DictCursor
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

# ---------------- Config ----------------
# Apne MySQL ke hisaab se badlo (ya environment variables set karo)
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", "your_mysql_password"),
    "database": os.getenv("DB_NAME", "todo_app"),
    "cursorclass": DictCursor,
    "autocommit": True,
}
SECRET_KEY = os.getenv("SECRET_KEY", "change-this-secret-key-in-production")
TOKEN_HOURS = 12

app = FastAPI(title="Todo App")


# ---------------- DB helpers ----------------
def get_db():
    conn = pymysql.connect(**DB_CONFIG)
    try:
        yield conn
    finally:
        conn.close()


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()
    return f"{salt}${h}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, h = stored.split("$")
    except ValueError:
        return False
    check = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()
    return hmac.compare_digest(check, h)


@app.on_event("startup")
def create_default_admin():
    """Pehli baar start hone par admin user bana deta hai."""
    conn = pymysql.connect(**DB_CONFIG)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE role='admin' LIMIT 1")
            if not cur.fetchone():
                cur.execute(
                    "INSERT INTO users (username, password_hash, role) VALUES (%s, %s, 'admin')",
                    ("admin", hash_password("admin123")),
                )
                print("Default admin created -> username: admin, password: admin123")
    finally:
        conn.close()


# ---------------- Auth ----------------
def create_token(user: dict) -> str:
    payload = {
        "sub": str(user["id"]),
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=TOKEN_HOURS),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")


def get_current_user(authorization: Optional[str] = Header(None), conn=Depends(get_db)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Login required")
    token = authorization.split(" ", 1)[1]
    try:
        data = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid or expired token")
    with conn.cursor() as cur:
        cur.execute("SELECT id, username, role FROM users WHERE id=%s", (int(data["sub"]),))
        user = cur.fetchone()
    if not user:
        raise HTTPException(401, "User not found")
    return user


def require_admin(user=Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Admin only")
    return user


# ---------------- Schemas ----------------
class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=4, max_length=100)


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: Optional[str] = ""
    user_id: Optional[int] = None  # sirf admin use kar sakta hai (kisi aur ko task dene ke liye)


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = None
    status: Optional[str] = None


# ---------------- Auth routes ----------------
@app.post("/api/register")
def register(body: Credentials, conn=Depends(get_db)):
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM users WHERE username=%s", (body.username,))
        if cur.fetchone():
            raise HTTPException(400, "Username already taken")
        cur.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (%s, %s, 'user')",
            (body.username, hash_password(body.password)),
        )
    return {"message": "Registered. Ab login karo."}


@app.post("/api/login")
def login(body: Credentials, conn=Depends(get_db)):
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM users WHERE username=%s", (body.username,))
        user = cur.fetchone()
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(401, "Wrong username or password")
    return {
        "token": create_token(user),
        "user": {"id": user["id"], "username": user["username"], "role": user["role"]},
    }


@app.get("/api/me")
def me(user=Depends(get_current_user)):
    return user


# ---------------- Task routes ----------------
@app.get("/api/tasks")
def list_tasks(user=Depends(get_current_user), conn=Depends(get_db)):
    with conn.cursor() as cur:
        if user["role"] == "admin":
            cur.execute(
                "SELECT t.id, t.title, t.description, t.status, t.created_at, "
                "t.user_id, u.username AS owner FROM tasks t "
                "JOIN users u ON u.id = t.user_id ORDER BY t.created_at DESC"
            )
        else:
            cur.execute(
                "SELECT t.id, t.title, t.description, t.status, t.created_at, "
                "t.user_id, u.username AS owner FROM tasks t "
                "JOIN users u ON u.id = t.user_id WHERE t.user_id=%s "
                "ORDER BY t.created_at DESC",
                (user["id"],),
            )
        rows = cur.fetchall()
    for r in rows:
        r["created_at"] = r["created_at"].strftime("%d %b %Y, %H:%M")
    return rows


@app.post("/api/tasks")
def add_task(body: TaskIn, user=Depends(get_current_user), conn=Depends(get_db)):
    owner_id = user["id"]
    if body.user_id and body.user_id != user["id"]:
        if user["role"] != "admin":
            raise HTTPException(403, "Sirf admin dusre user ko task de sakta hai")
        owner_id = body.user_id
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM users WHERE id=%s", (owner_id,))
        if not cur.fetchone():
            raise HTTPException(404, "User not found")
        cur.execute(
            "INSERT INTO tasks (title, description, user_id, created_by) VALUES (%s,%s,%s,%s)",
            (body.title, body.description or "", owner_id, user["id"]),
        )
        task_id = cur.lastrowid
    return {"id": task_id, "message": "Task added"}


def _get_task_or_404(conn, task_id: int, user: dict):
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM tasks WHERE id=%s", (task_id,))
        task = cur.fetchone()
    if not task:
        raise HTTPException(404, "Task not found")
    if user["role"] != "admin" and task["user_id"] != user["id"]:
        raise HTTPException(403, "Ye task tumhara nahi hai")
    return task


@app.put("/api/tasks/{task_id}")
def update_task(task_id: int, body: TaskUpdate, user=Depends(get_current_user), conn=Depends(get_db)):
    task = _get_task_or_404(conn, task_id, user)
    if body.status and body.status not in ("pending", "in_progress", "done"):
        raise HTTPException(400, "Invalid status")
    title = body.title if body.title is not None else task["title"]
    desc = body.description if body.description is not None else task["description"]
    status = body.status if body.status is not None else task["status"]
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE tasks SET title=%s, description=%s, status=%s WHERE id=%s",
            (title, desc, status, task_id),
        )
    return {"message": "Task updated"}


@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: int, user=Depends(get_current_user), conn=Depends(get_db)):
    _get_task_or_404(conn, task_id, user)
    with conn.cursor() as cur:
        cur.execute("DELETE FROM tasks WHERE id=%s", (task_id,))
    return {"message": "Task deleted"}


# ---------------- Admin routes ----------------
@app.get("/api/users")
def list_users(admin=Depends(require_admin), conn=Depends(get_db)):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT u.id, u.username, u.role, COUNT(t.id) AS total_tasks "
            "FROM users u LEFT JOIN tasks t ON t.user_id = u.id "
            "GROUP BY u.id ORDER BY u.id"
        )
        return cur.fetchall()


@app.delete("/api/users/{user_id}")
def delete_user(user_id: int, admin=Depends(require_admin), conn=Depends(get_db)):
    if user_id == admin["id"]:
        raise HTTPException(400, "Admin khud ko delete nahi kar sakta")
    with conn.cursor() as cur:
        cur.execute("DELETE FROM users WHERE id=%s", (user_id,))
    return {"message": "User deleted"}


# ---------------- Frontend ----------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")


@app.get("/")
def index():
    return FileResponse(os.path.join(BASE_DIR, "static", "index.html"))
