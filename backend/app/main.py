"""Creates the FastAPI app and plugs in routers. Business logic does not belong here."""
from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.core import health

app = FastAPI(title="AirPool AI", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

api_v1 = APIRouter(prefix="/api/v1")
api_v1.include_router(health.router)
# Later phases add: auth, passengers, flights, requests, groups, ... (see docs/api-design.md)

app.include_router(api_v1)
