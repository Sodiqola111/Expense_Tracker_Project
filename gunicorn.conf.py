# Gunicorn reads this file automatically (start command: gunicorn app:app).
# One worker is required: expenses and accounts live in this process's memory.
workers = 1
timeout = 60  # a sleeping free instance can be slow on the first request
