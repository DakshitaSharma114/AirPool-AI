"""GET /api/v1/health: is the app alive, and can it reach the database?"""
from fastapi import APIRouter, Response

from app import db

router = APIRouter(tags=["health"])


@router.get("/health")
def health(response: Response) -> dict:
    state = db.check_database()
    healthy = state["database"] == "up" and state["postgis"] is not None
    if not healthy:
        response.status_code = 503
    return {"status": "ok" if healthy else "degraded", **state}
