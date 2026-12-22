from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.errors import AppError
from app.modules.auth.deps import CurrentUser
from app.modules.places.schemas import PlaceOut
from app.modules.places.service import PlacesService, get_places_service

router = APIRouter(prefix="/places", tags=["places"])
Service = Annotated[PlacesService, Depends(get_places_service)]
Lat = Annotated[float, Query(ge=-90, le=90)]
Lng = Annotated[float, Query(ge=-180, le=180)]


@router.get("/search", response_model=list[PlaceOut])
def search(user: CurrentUser, service: Service,
           q: Annotated[str, Query(min_length=3, max_length=100)],
           lat: Annotated[float | None, Query(ge=-90, le=90)] = None,
           lng: Annotated[float | None, Query(ge=-180, le=180)] = None):
    if (lat is None) != (lng is None):
        raise AppError(422, "VALIDATION_ERROR", "Give both lat and lng, or neither.")
    return service.search(user.id, q, (lat, lng) if lat is not None else None)


@router.get("/reverse", response_model=PlaceOut)
def reverse(user: CurrentUser, service: Service, lat: Lat, lng: Lng):
    return service.reverse(user.id, lat, lng)
