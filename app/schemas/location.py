from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.schemas.customer import CustomerCreate


class Location(BaseModel):
    id: UUID
    customer_id: UUID
    manager_id: UUID | None = None
    name: str
    address: str
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    priority: int = Field(default=1, ge=1, le=3)
    created_at: datetime


class LocationCreate(BaseModel):
    """Give an existing customer_id or a new customer; leave out latitude/longitude to geocode the address."""

    customer_id: UUID | None = None
    customer: CustomerCreate | None = None
    name: str = Field(min_length=1)
    address: str = Field(min_length=1)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    priority: int = Field(default=1, ge=1, le=3)

    @model_validator(mode="after")
    def _check_customer_and_coordinates(self) -> "LocationCreate":
        if (self.customer_id is None) == (self.customer is None):
            raise ValueError("Give exactly one of customer_id or customer.")
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Give both latitude and longitude, or neither to geocode the address.")
        return self
