"""ASGI entry point: uvicorn bootstrap.server:app --app-dir src"""

from bootstrap.app import create_app

app = create_app()
