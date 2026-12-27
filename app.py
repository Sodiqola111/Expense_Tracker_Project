"""Expense Tracker API: login, per-user expenses and dashboard totals."""
import math
import os
import re
import secrets
from collections import defaultdict
from datetime import date
from functools import wraps

from flask import Flask, g, jsonify, request, send_from_directory
from flask_cors import CORS
from itsdangerous import BadSignature, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024  # reject huge request bodies

# --- Settings (override with environment variables on Render) -------------
LOCAL_ORIGINS = [
    "http://127.0.0.1:5000", "http://localhost:5000",
    "http://127.0.0.1:5500", "http://localhost:5500",
]
DEFAULT_FRONTEND = "https://moxieinfotech-expensetracker.netlify.app"
# FRONTEND_ORIGIN can hold one address or several separated by commas.
# Your Netlify address is always allowed, so a typo in the variable cannot lock you out.
configured = [o.strip().rstrip("/")
              for o in os.environ.get("FRONTEND_ORIGIN", "").split(",") if o.strip()]
CORS(app, origins=[DEFAULT_FRONTEND, *configured, *LOCAL_ORIGINS])

# Signs login tokens. Set SECRET_KEY on Render; a random one is used otherwise
# (everyone is simply logged out when the server restarts, like the data).
SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
TOKEN_MAX_AGE = 8 * 60 * 60  # seconds
tokens = URLSafeTimedSerializer(SECRET_KEY, salt="expense-tracker-login")

# Demo accounts for this project. Override with USERS="name:password,name:password".
# Only password hashes are kept in memory.
DEMO_USERS = "student1:1234,student2:5678"


def load_users():
    users = {}
    for pair in os.environ.get("USERS", DEMO_USERS).split(","):
        name, _, password = pair.partition(":")
        name = name.strip().lower()
        if name and password:
            users[name] = generate_password_hash(password)
    return users


USERS = load_users()
USERNAME_PATTERN = re.compile(r"^[a-z0-9_]{3,20}$")
MIN_PASSWORD = 6
MAX_PASSWORD = 64
MAX_USERS = 200  # stops the in-memory user list from growing without limit

CATEGORIES = ["Food", "Transport", "Bills", "Other"]
MAX_DESCRIPTION = 60
MAX_AMOUNT = 1_000_000_000

# Data lives in memory, so it resets when the server restarts or sleeps.
expenses = []
next_id = 1


# --- Serve the frontend (only these three files) --------------------------
PAGES = {"": "index.html", "index.html": "index.html",
         "app.js": "app.js", "styles.css": "styles.css"}


@app.get("/")
@app.get("/<path:filename>")
def frontend(filename=""):
    if filename not in PAGES:
        return error("Not found.", 404)
    return send_from_directory(app.root_path, PAGES[filename])


# --- Helpers ---------------------------------------------------------------
def error(message, status, field=None):
    body = {"error": message}
    if field:
        body["field"] = field
    return jsonify(body), status


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        username = None
        if header.startswith("Bearer "):
            try:
                data = tokens.loads(header[7:], max_age=TOKEN_MAX_AGE)
                username = data.get("u") if isinstance(data, dict) else None
            except BadSignature:  # also covers expired tokens
                pass
        if username not in USERS:
            return error("Please log in to continue.", 401)
        g.user = username
        return view(*args, **kwargs)
    return wrapper


def public(expense):
    return {k: expense[k] for k in ("id", "description", "amount", "category", "date")}


def my_expenses():
    return [e for e in expenses if e["owner"] == g.user]


def find_mine(expense_id):
    return next((e for e in my_expenses() if e["id"] == expense_id), None)


def clean_expense(data):
    """Return (clean, None) for good input or (None, (field, message))."""
    description = data.get("description")
    if not isinstance(description, str) or not description.strip():
        return None, ("description", "Description is required.")
    description = description.strip()
    if len(description) > MAX_DESCRIPTION:
        return None, ("description", f"Use at most {MAX_DESCRIPTION} characters.")

    amount = data.get("amount")
    if isinstance(amount, bool) or not isinstance(amount, (int, float)) or not math.isfinite(amount):
        return None, ("amount", "Amount must be a number.")
    if round(amount, 2) <= 0:
        return None, ("amount", "Amount must be greater than 0.")
    if amount > MAX_AMOUNT:
        return None, ("amount", "Amount is too large.")

    category = data.get("category")
    if not isinstance(category, str) or category not in CATEGORIES:
        return None, ("category", f"Category must be one of: {', '.join(CATEGORIES)}.")

    when = data.get("date")
    if when in (None, ""):
        when = date.today().isoformat()
    else:
        try:
            if not isinstance(when, str) or len(when) != 10:
                raise ValueError
            when = date.fromisoformat(when).isoformat()
        except ValueError:
            return None, ("date", "Enter a valid date (YYYY-MM-DD).")

    return {"description": description, "amount": round(float(amount), 2),
            "category": category, "date": when}, None


def read_expense_body():
    """Return (clean, error_response) from the JSON body of a request."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, error("Send the expense as JSON.", 400)
    clean, problem = clean_expense(data)
    if problem:
        return None, error(problem[1], 400, problem[0])
    return clean, None


# --- Sign up and login ----------------------------------------------------
def read_credentials():
    """Return (username, password, error_response) from the JSON body."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, None, error("Send the details as JSON.", 400)
    username, password = data.get("username"), data.get("password")
    if not isinstance(username, str) or not username.strip():
        return None, None, error("Username is required.", 400, "username")
    if not isinstance(password, str) or not password:
        return None, None, error("Password is required.", 400, "password")
    return username.strip().lower(), password, None


def session_response(username, status=200):
    return jsonify({"token": tokens.dumps({"u": username}), "username": username}), status


@app.post("/api/register")
def register():
    username, password, bad = read_credentials()
    if bad:
        return bad
    if not USERNAME_PATTERN.match(username):
        return error("Use 3 to 20 letters, numbers or underscores.", 400, "username")
    if len(password) < MIN_PASSWORD:
        return error(f"Use at least {MIN_PASSWORD} characters.", 400, "password")
    if len(password) > MAX_PASSWORD:
        return error(f"Use at most {MAX_PASSWORD} characters.", 400, "password")
    if username in USERS:
        return error("That username is already taken.", 409, "username")
    if len(USERS) >= MAX_USERS:
        return error("Sign-ups are full right now.", 400)
    USERS[username] = generate_password_hash(password)
    return session_response(username, 201)


@app.post("/api/login")
def login():
    username, password, bad = read_credentials()
    if bad:
        return bad
    stored = USERS.get(username)
    if stored is None or not check_password_hash(stored, password):
        return error("Wrong username or password.", 401)
    return session_response(username)


# --- Expenses (each user only sees their own) ------------------------------
@app.get("/api/expenses")
@login_required
def list_expenses():
    category = request.args.get("category")
    items = my_expenses()
    if category:
        items = [e for e in items if e["category"] == category]
    items.sort(key=lambda e: (e["date"], e["id"]), reverse=True)
    return jsonify([public(e) for e in items])


@app.post("/api/expenses")
@login_required
def add_expense():
    global next_id
    clean, bad = read_expense_body()
    if bad:
        return bad
    expense = {"id": next_id, "owner": g.user, **clean}
    expenses.append(expense)
    next_id += 1
    return jsonify(public(expense)), 201


@app.put("/api/expenses/<int:expense_id>")
@login_required
def update_expense(expense_id):
    expense = find_mine(expense_id)
    if expense is None:
        return error("Expense not found.", 404)
    clean, bad = read_expense_body()
    if bad:
        return bad
    expense.update(clean)
    return jsonify(public(expense))


@app.delete("/api/expenses/<int:expense_id>")
@login_required
def delete_expense(expense_id):
    expense = find_mine(expense_id)
    if expense is None:
        return error("Expense not found.", 404)
    expenses.remove(expense)
    return jsonify({"message": "Deleted."})


@app.get("/api/expenses/summary")
@login_required
def summary():
    mine = my_expenses()
    total = round(sum(e["amount"] for e in mine), 2)
    per_category = {c: round(sum(e["amount"] for e in mine if e["category"] == c), 2)
                    for c in CATEGORIES}

    months = defaultdict(float)
    for e in mine:
        months[e["date"][:7]] += e["amount"]
    by_month = [{"month": m, "total": round(months[m], 2)} for m in sorted(months)[-6:]]

    largest = max(mine, key=lambda e: e["amount"], default=None)
    return jsonify({
        "total": total,
        "per_category": per_category,
        "count": len(mine),
        "average": round(total / len(mine), 2) if mine else 0,
        "top_category": max(per_category, key=per_category.get) if mine else None,
        "largest": {"description": largest["description"], "amount": largest["amount"]} if largest else None,
        "by_month": by_month,
    })


# --- Errors ----------------------------------------------------------------
@app.errorhandler(404)
def not_found(_):
    return error("Not found.", 404)


@app.errorhandler(405)
def not_allowed(_):
    return error("That action is not allowed.", 405)


@app.errorhandler(413)
def too_large(_):
    return error("That request is too large.", 413)


@app.errorhandler(500)
def server_error(_):
    return error("Something went wrong. Please try again.", 500)


@app.after_request
def harden(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1", port=5000)
