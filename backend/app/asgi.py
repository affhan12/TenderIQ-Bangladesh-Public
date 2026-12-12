"""ASGI entry point: ``uvicorn app.asgi:app``. Settings are read from the environment / .env."""

from app.main import create_app

app = create_app()
