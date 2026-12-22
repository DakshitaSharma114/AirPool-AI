import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Airport(Base):
    __tablename__ = "airports"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    code: Mapped[str]
    name: Mapped[str]
    lat: Mapped[float]
    lng: Mapped[float]  # the spatial `location` column is derived by the database


class Flight(Base):
    __tablename__ = "flights"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    flight_no: Mapped[str]
    airline: Mapped[str]
    airport_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("airports.id"))
    terminal: Mapped[str]
    scheduled_arrival: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    estimated_arrival: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(default="scheduled")
