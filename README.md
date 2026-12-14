# Expense Tracker

**Name:** LAWAL SODIQ OLANREWAJU  
**Student ID:** KSF-1121

Record spending and see where the money goes.

## Run locally
    cd backend
    python -m venv venv
    source venv/bin/activate      # Windows: venv\Scripts\activate
    pip install -r requirements.txt
    python app.py

In a second terminal:

    cd frontend
    python -m http.server 5000

Open http://127.0.0.1:5000/

## Deploy
- Render: root directory `backend`, build `pip install -r requirements.txt`,
  start `gunicorn app:app`, env var `FRONTEND_ORIGIN` = your Netlify URL.
- Netlify: publish directory `frontend`.

## Endpoints
| Method | Path | Purpose |
|---|---|---|
| GET | /api/expenses | List expenses (`?category=Food` filters) |
| POST | /api/expenses | Add an expense |
| DELETE | /api/expenses/<id> | Delete an expense |
| GET | /api/expenses/summary | Totals and count |

Data is kept in memory, so it resets when the server restarts or sleeps.

## Live links
- API:(https://expense-tracker-project-bepi.onrender.com/)
- Frontend: https://moxieinfotech-expensetracker.netlify.app/
