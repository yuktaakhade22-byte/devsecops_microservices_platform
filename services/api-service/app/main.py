"""FastAPI application for the SecureTask API Service."""

from fastapi import FastAPI

from app.api.router import api_router

app = FastAPI(title="SecureTask API Service")
app.include_router(api_router)
