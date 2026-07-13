import os

# Gunicorn configuration file for Render.com deployment
# This file is automatically loaded by Gunicorn when starting up.

# Bind to the port provided by Render environment (defaults to 5000 for local)
bind = "0.0.0.0:" + os.getenv("PORT", "5000")

# Extend timeout to 180 seconds to allow downloading Hugging Face embeddings
# model (sentence-transformers/all-MiniLM-L6-v2) on initial startup.
timeout = 180

# Keep worker count to 1 on Render Free Tier to minimize memory usage
workers = 1
