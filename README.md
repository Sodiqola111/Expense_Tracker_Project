# Expense Tracker

**Name:** LAWAL SODIQ OLANREWAJU  
**Student ID:** KSF-1121  
**Project chosen:** Expense Tracker (MTA Project 1000 Capstone 2026)

A web app to record what you spend. Users log in, add expenses, and see a dashboard
whose totals are calculated by the Flask API (not in the browser).

## Live links
- API: https://expense-tracker-project-bepi.onrender.com
- Frontend: https://moxieinfotech-expensetracker.netlify.app/

## Login accounts
| Username | Password |
|---|---|
| student1 | 1234 |
| student2 | 5678 |

Each user only sees and changes their own expenses.

## Features
- Login and logout (signed token, expires after 8 hours)
- Add, edit and delete expenses (description, amount, category, date)
- Errors shown under each field; the button is disabled while sending
- Category filter that asks the API for the filtered list
- Dashboard from the API: total spent, number of expenses, average, top category,
  largest expense, spending by category and spending by month
- Loading, error (with Try again), empty and success states on every screen
- Data is shown with `textContent`, never `innerHTML`

## Tools used
Python, Flask, Flask-CORS, Gunicorn, HTML, CSS, JavaScript (fetch), Git, GitHub, Render, Netlify, VS Code

## Endpoints
`POST /api/login` is public. Every other `/api/...` endpoint needs the header
`Authorization: Bearer <token>`.

| Method | Path | Purpose |
|---|---|---|
| POST | /api/login | Body `{username, password}`. Returns `{token, username}` |
| GET | /api/expenses | List your expenses (`?category=Food` filters) |
| POST | /api/expenses | Add an expense. Returns it with status 201 |
| PUT | /api/expenses/<id> | Edit an expense |
| DELETE | /api/expenses/<id> | Delete an expense (404 if it does not exist) |
| GET | /api/expenses/summary | Totals, per category, count, average, top category, largest, by month |

An expense looks like:
`{"id": 1, "description": "Lunch", "amount": 2500, "category": "Food", "date": "2026-12-10"}`

Rules checked by the backend (bad input returns 400 with the wrong `field` named):
description required and at most 60 characters; amount a number greater than 0;
category one of Food, Transport, Bills, Other; date valid (defaults to today).
Missing or bad login returns 401.

## Run it on your computer
    python -m venv .venv
    .venv\Scripts\activate          # Mac/Linux: source .venv/bin/activate
    pip install -r requirements.txt
    python app.py

Open http://127.0.0.1:5000 (Flask serves the frontend too).

Run the automated tests:

    python -m unittest -v test_api

## Deploy
- **Render** (backend): build `pip install -r requirements.txt`, start `gunicorn app:app`.
  Environment variables:
  - `FRONTEND_ORIGIN` = your Netlify address (the only website allowed by CORS)
  - `SECRET_KEY` = any long random text (signs the login tokens)
  - `USERS` (optional) = `name:password,name:password` to change the accounts
- **Netlify** (frontend): publish `index.html`, `app.js` and `styles.css`.
  `API_URL` at the top of `app.js` holds the Render address.
- Keep one Gunicorn worker (the default), because the data lives in memory.

## Important: data resets
Data is kept in a Python list on the server, so **it resets when the server restarts
or sleeps** (a free Render service sleeps when nobody uses it, and the first request is
slow, so the app shows "Loading..." while it wakes up). Users are logged out at the same time
if `SECRET_KEY` is not set.

## Security notes
- The backend never trusts the browser: it checks every field itself.
- CORS only allows your own frontend address.
- Passwords are kept as hashes in memory, and secrets come from environment variables.
- The server only serves `index.html`, `app.js` and `styles.css`, not the Python code.
