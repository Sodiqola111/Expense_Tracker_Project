"""Expense Tracker API."""
import os
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

app = Flask(__name__)

FRONTEND_ORIGIN = os.environ.get("FRONTEND_ORIGIN", "http://127.0.0.1:5000")
CORS(app, origins=[FRONTEND_ORIGIN, "http://127.0.0.1:5500"])

CATEGORIES = ["Food", "Transport", "Bills", "Other"]
MAX_DESCRIPTION = 60

expenses = []
next_id = 1

# --- SERVE FRONTEND ---
@app.route('/')
def home():
    return send_from_directory('.', 'index.html')

@app.route('/<path:filename>')
def static_files(filename):
    return send_from_directory('.', filename)

# --- HELPERS ---
def error(message, status, field=None):
    body = {"error": message}
    if field:
        body["field"] = field
    return jsonify(body), status

def validate_expense(data):
    description = data.get("description")
    if not isinstance(description, str) or not description.strip():
        return "description", "Description is required."
    if len(description.strip()) > MAX_DESCRIPTION:
        return "description", f"Use at most {MAX_DESCRIPTION} characters."

    amount = data.get("amount")
    if isinstance(amount, bool) or not isinstance(amount, (int, float)):
        return "amount", "Amount must be a number."
    if amount <= 0:
        return "amount", "Amount must be greater than 0."

    category = data.get("category")
    if category not in CATEGORIES:
        return "category", "Pick a valid category."

    return None

# --- API ---
@app.get("/api/expenses")
def list_expenses():
    category = request.args.get("category")
    if category:
        return jsonify([e for e in expenses if e["category"] == category])
    return jsonify(expenses)

@app.post("/api/expenses")
def add_expense():
    global next_id
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error("Send the expense as JSON.", 400)

    problem = validate_expense(data)
    if problem:
        field, message = problem
        return error(message, 400, field)

    expense = {
        "id": next_id,
        "description": data["description"].strip(),
        "amount": float(data["amount"]),
        "category": data["category"]
    }
    expenses.append(expense)
    next_id += 1
    return jsonify(expense), 201

@app.delete("/api/expenses/<int:expense_id>")
def delete_expense(expense_id):
    for e in expenses:
        if e["id"] == expense_id:
            expenses.remove(e)
            return jsonify({"message": "Deleted."}), 200
    return error("Expense not found.", 404)

@app.get("/api/expenses/summary")
def summary():
    total = sum(e["amount"] for e in expenses)
    per_category = {c: sum(e["amount"] for e in expenses if e["category"] == c) for c in CATEGORIES}
    return jsonify({
        "total": total,
        "per_category": per_category,
        "count": len(expenses)
    })

# --- ERRORS ---
@app.errorhandler(404)
def not_found(_):
    return error("Not found.", 404)

@app.errorhandler(405)
def not_allowed(_):
    return error("That action is not allowed.", 405)

@app.errorhandler(500)
def server_error(_):
    return error("Something went wrong. Please try again.", 500)

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1", port=5000)