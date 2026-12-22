"""Creates the FastAPI app and plugs in routers. Business logic does not belong here."""
from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.core import health
from app.core.errors import install_error_handlers
from app.modules.auth.router import router as auth_router
from app.modules.flights.router import router as flights_router
from app.modules.places.router import router as places_router
from app.modules.requests.router import router as requests_router

app = FastAPI(title="AirPool AI", version="0.3.0")
install_error_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

api_v1 = APIRouter(prefix="/api/v1")
api_v1.include_router(health.router)
api_v1.include_router(auth_router)
api_v1.include_router(flights_router)
api_v1.include_router(places_router)
api_v1.include_router(requests_router)
# Later phases add: groups, passengers, simulator, ... (see docs/api-design.md)

app.include_router(api_v1)
