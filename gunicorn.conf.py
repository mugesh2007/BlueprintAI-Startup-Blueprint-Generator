import os

# Gunicorn configuration for Render.com deployment.
# Referenced explicitly: gunicorn --config gunicorn.conf.py app:app

# Render injects $PORT at runtime (default 10000).  Must bind 0.0.0.0 or
# Render's port scanner will never see the open port.
bind = "0.0.0.0:" + os.getenv("PORT", "10000")

# Single worker — keeps RAM well below Render's 512 MB free-tier cap.
workers = 1

# Allow slow watsonx.ai LLM calls (can take 30-60 s) without worker timeout.
timeout = 300

# Log to stdout so Render captures everything in the dashboard.
accesslog = "-"
errorlog  = "-"
loglevel  = "info"
