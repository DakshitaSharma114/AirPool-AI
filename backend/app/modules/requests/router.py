import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from app.db import DbSession
from app.modules.auth.deps import CurrentUser
from app.modules.requests import service
from app.modules.requests.schemas import RideRequestCreate, RideRequestOut
from app.modules.routing.service import RoadDistanceService, get_road_service

router = APIRouter(prefix="/ride-requests", tags=["ride requests"])
Roads = Annotated[RoadDistanceService, Depends(get_road_service)]


@router.post("", response_model=RideRequestOut, status_code=201)
def create(body: RideRequestCreate, user: CurrentUser, db: DbSession, roads: Roads):
    return service.create(db, user, body, roads)


@router.get("", response_model=list[RideRequestOut])
def list_mine(user: CurrentUser, db: DbSession):
    return service.list_mine(db, user)


@router.get("/{request_id}", response_model=RideRequestOut)
def get_one(request_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return service.get(db, user, request_id)


@router.delete("/{request_id}", response_model=RideRequestOut)
def cancel(request_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return service.cancel(db, user, request_id)
