from datetime import datetime

from pydantic import BaseModel


class AirportOut(BaseModel):
    code: str
    name: str
    lat: float
    lng: float


class FlightOut(BaseModel):
    flight_no: str
    airline: str
    terminal: str
    scheduled_arrival: datetime
    estimated_arrival: datetime
    status: str
    delay_minutes: int
    airport: AirportOut
