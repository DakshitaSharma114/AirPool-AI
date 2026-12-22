import re
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

FLIGHT_RE = re.compile(r"^[A-Z0-9]{2}\d{1,4}$")


class RideRequestCreate(BaseModel):
    flight_no: str
    drop_label: str = Field(min_length=1, max_length=120)
    drop_lat: float = Field(ge=-90, le=90)
    drop_lng: float = Field(ge=-180, le=180)
    bags: int = Field(ge=0, le=4)
    max_wait_minutes: int = Field(ge=5, le=60)
    women_only: bool = False

    @field_validator("flight_no")
    @classmethod
    def _flight(cls, value: str) -> str:
        value = re.sub(r"\s", "", value).upper()
        if not FLIGHT_RE.match(value):
            raise ValueError("Enter a flight number such as AI123.")
        return value

    @field_validator("drop_label")
    @classmethod
    def _label(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Enter a drop-off area.")
        return value


class RideRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    flight_no: str
    terminal: str
    drop_label: str
    bags: int
    women_only: bool
    max_wait_minutes: int
    ready_at: datetime
    solo_fare_paise: int
    drop_distance_km: float
    distance_source: str  # "road" or "estimate"
    created_at: datetime
    group_id: uuid.UUID | None = None  # filled in once matching exists (Phase 4)
