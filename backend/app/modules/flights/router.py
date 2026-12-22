from fastapi import APIRouter, Depends

from app.db import DbSession
from app.modules.auth.deps import current_user
from app.modules.flights import service
from app.modules.flights.schemas import FlightOut

router = APIRouter(prefix="/flights", tags=["flights"], dependencies=[Depends(current_user)])


@router.get("/{flight_no}", response_model=FlightOut)
def get_flight(flight_no: str, db: DbSession):
    flight = service.find_flight(db, flight_no)
    return service.to_out(flight, service.get_airport(db, flight.airport_id))
