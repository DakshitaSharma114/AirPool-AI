import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class RideRequest(Base):
    __tablename__ = "ride_requests"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    flight_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("flights.id"))
    airport_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("airports.id"))
    flight_no: Mapped[str]
    terminal: Mapped[str]
    drop_label: Mapped[str]
    drop_lat: Mapped[float]
    drop_lng: Mapped[float]
    ready_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    max_wait_minutes: Mapped[int]
    bags: Mapped[int]
    seats_needed: Mapped[int] = mapped_column(default=1)
    women_only: Mapped[bool] = mapped_column(default=False)
    status: Mapped[str] = mapped_column(default="pending")
    solo_fare_paise: Mapped[int]
    drop_distance_km: Mapped[float]
    distance_source: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
