"""Assemble routers without mixing API and business logic."""
from fastapi import APIRouter

from app.api.health import router as health_router
from app.api.operations import router as ops_router
from app.api.routes import router as v1_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(v1_router)
api_router.include_router(ops_router)
