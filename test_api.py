"""Run with:  python -m unittest -v test_api"""
import unittest

import app as backend


class ApiTests(unittest.TestCase):
    def setUp(self):
        backend.expenses.clear()
        backend.next_id = 1
        self.client = backend.app.test_client()
        self.s1 = self.login("student1", "1234")
        self.s2 = self.login("student2", "5678")

    def login(self, username, password):
        res = self.client.post("/api/login", json={"username": username, "password": password})
        self.assertEqual(res.status_code, 200)
        return {"Authorization": f"Bearer {res.json['token']}"}

    def add(self, headers, description="Lunch", amount=2500, category="Food", **extra):
        return self.client.post("/api/expenses", headers=headers, json={
            "description": description, "amount": amount, "category": category, **extra})

    # ----- login -----
    def test_both_accounts_log_in(self):
        for name, password in (("student1", "1234"), ("student2", "5678")):
            res = self.client.post("/api/login", json={"username": name, "password": password})
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.json["username"], name)

    def test_wrong_password_rejected(self):
        res = self.client.post("/api/login", json={"username": "student1", "password": "5678"})
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json["error"], "Wrong username or password.")

    def test_missing_login_fields(self):
        res = self.client.post("/api/login", json={"username": "", "password": "x"})
        self.assertEqual((res.status_code, res.json["field"]), (400, "username"))
        res = self.client.post("/api/login", json={"username": "student1"})
        self.assertEqual((res.status_code, res.json["field"]), (400, "password"))

    def test_expenses_need_login(self):
        self.assertEqual(self.client.get("/api/expenses").status_code, 401)
        bad = {"Authorization": "Bearer not-a-real-token"}
        self.assertEqual(self.client.get("/api/expenses", headers=bad).status_code, 401)
        self.assertEqual(self.client.get("/api/expenses/summary").status_code, 401)

    def test_expired_token_rejected(self):
        old = backend.TOKEN_MAX_AGE
        backend.TOKEN_MAX_AGE = -1
        try:
            self.assertEqual(self.client.get("/api/expenses", headers=self.s1).status_code, 401)
        finally:
            backend.TOKEN_MAX_AGE = old

    # ----- add -----
    def test_add_valid_expense(self):
        res = self.add(self.s1)
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json["amount"], 2500)
        self.assertNotIn("owner", res.json)
        summary = self.client.get("/api/expenses/summary", headers=self.s1).json
        self.assertEqual(summary["total"], 2500)
        self.assertEqual(summary["per_category"]["Food"], 2500)
        self.assertEqual(summary["count"], 1)

    def test_empty_description(self):
        res = self.add(self.s1, description="  ")
        self.assertEqual((res.status_code, res.json["field"]), (400, "description"))

    def test_description_too_long(self):
        res = self.add(self.s1, description="x" * 61)
        self.assertEqual((res.status_code, res.json["field"]), (400, "description"))
        self.assertEqual(self.add(self.s1, description="x" * 60).status_code, 201)

    def test_bad_amounts(self):
        for amount in (0, -50, "100", None, True, float("nan"), float("inf"), 0.001, 10**12):
            res = self.add(self.s1, amount=amount)
            self.assertEqual((res.status_code, res.json["field"]), (400, "amount"), amount)
        self.assertEqual(self.add(self.s1, amount=0).json["error"], "Amount must be greater than 0.")

    def test_bad_category(self):
        for category in ("Games", "", None, ["Food"]):
            res = self.add(self.s1, category=category)
            self.assertEqual((res.status_code, res.json["field"]), (400, "category"))

    def test_bad_date(self):
        for when in ("2026-13-45", "yesterday", 5, "20261214"):
            res = self.add(self.s1, date=when)
            self.assertEqual((res.status_code, res.json["field"]), (400, "date"), when)

    def test_date_defaults_to_today(self):
        self.assertEqual(len(self.add(self.s1).json["date"]), 10)

    def test_non_json_body(self):
        res = self.client.post("/api/expenses", headers=self.s1, data="hello")
        self.assertEqual(res.status_code, 400)

    # ----- list / filter -----
    def test_filter_by_category_and_order(self):
        self.add(self.s1, "Bus", 300, "Transport", date="2026-12-01")
        self.add(self.s1, "Rice", 900, "Food", date="2026-12-03")
        self.add(self.s1, "Beans", 500, "Food", date="2026-12-02")
        food = self.client.get("/api/expenses?category=Food", headers=self.s1).json
        self.assertEqual([e["description"] for e in food], ["Rice", "Beans"])
        self.assertEqual(len(self.client.get("/api/expenses", headers=self.s1).json), 3)

    # ----- each user sees only their own -----
    def test_users_are_separate(self):
        expense_id = self.add(self.s1).json["id"]
        self.add(self.s2, "Bus", 300, "Transport")
        self.assertEqual(len(self.client.get("/api/expenses", headers=self.s1).json), 1)
        self.assertEqual(len(self.client.get("/api/expenses", headers=self.s2).json), 1)
        self.assertEqual(self.client.get("/api/expenses/summary", headers=self.s2).json["total"], 300)
        # student2 cannot delete or edit student1's expense
        self.assertEqual(self.client.delete(f"/api/expenses/{expense_id}", headers=self.s2).status_code, 404)
        res = self.client.put(f"/api/expenses/{expense_id}", headers=self.s2,
                              json={"description": "x", "amount": 1, "category": "Food"})
        self.assertEqual(res.status_code, 404)
        self.assertEqual(len(self.client.get("/api/expenses", headers=self.s1).json), 1)

    # ----- edit -----
    def test_edit_expense(self):
        expense_id = self.add(self.s1).json["id"]
        res = self.client.put(f"/api/expenses/{expense_id}", headers=self.s1, json={
            "description": "Dinner", "amount": 4000, "category": "Food", "date": "2026-12-05"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json["description"], "Dinner")
        self.assertEqual(self.client.get("/api/expenses/summary", headers=self.s1).json["total"], 4000)
        bad = self.client.put(f"/api/expenses/{expense_id}", headers=self.s1,
                              json={"description": "", "amount": 1, "category": "Food"})
        self.assertEqual((bad.status_code, bad.json["field"]), (400, "description"))

    # ----- delete -----
    def test_delete_and_missing_id(self):
        expense_id = self.add(self.s1).json["id"]
        self.assertEqual(self.client.delete(f"/api/expenses/{expense_id}", headers=self.s1).status_code, 200)
        self.assertEqual(self.client.get("/api/expenses/summary", headers=self.s1).json["total"], 0)
        res = self.client.delete("/api/expenses/999", headers=self.s1)
        self.assertEqual(res.status_code, 404)
        self.assertEqual(res.json["error"], "Expense not found.")

    # ----- summary -----
    def test_empty_summary(self):
        summary = self.client.get("/api/expenses/summary", headers=self.s1).json
        self.assertEqual(summary["count"], 0)
        self.assertEqual(summary["total"], 0)
        self.assertIsNone(summary["top_category"])
        self.assertIsNone(summary["largest"])
        self.assertEqual(summary["by_month"], [])

    def test_summary_numbers(self):
        self.add(self.s1, "Rice", 1000.10, "Food", date="2026-11-10")
        self.add(self.s1, "Bus", 200.20, "Transport", date="2026-12-01")
        self.add(self.s1, "Light", 5000, "Bills", date="2026-12-02")
        summary = self.client.get("/api/expenses/summary", headers=self.s1).json
        self.assertEqual(summary["total"], 6200.30)
        self.assertEqual(summary["count"], 3)
        self.assertEqual(summary["top_category"], "Bills")
        self.assertEqual(summary["largest"], {"description": "Light", "amount": 5000})
        self.assertEqual(summary["average"], 2066.77)
        self.assertEqual(summary["by_month"], [{"month": "2026-11", "total": 1000.10},
                                               {"month": "2026-12", "total": 5200.20}])

    # ----- general -----
    def test_friendly_errors_and_no_source_leak(self):
        self.assertEqual(self.client.get("/api/nothing").status_code, 404)
        self.assertEqual(self.client.get("/app.py").status_code, 404)
        self.assertEqual(self.client.get("/.git/config").status_code, 404)
        self.assertEqual(self.client.patch("/api/expenses", headers=self.s1).status_code, 405)

    def test_frontend_files_served(self):
        for path in ("/", "/index.html", "/app.js", "/styles.css"):
            res = self.client.get(path)
            self.assertEqual(res.status_code, 200, path)
            res.close()


if __name__ == "__main__":
    unittest.main()
