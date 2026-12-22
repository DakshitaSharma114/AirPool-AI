from pydantic import BaseModel


class PlaceOut(BaseModel):
    label: str  # a readable address, for example "Koregaon Park, Pune, Maharashtra"
    lat: float
    lng: float
