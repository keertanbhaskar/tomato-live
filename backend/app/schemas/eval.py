from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, model_validator


class EvalCustomerInput(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    email: EmailStr


class EvalRestaurantInput(EvalCustomerInput):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class EvalRiderInput(EvalCustomerInput):
    capacity: int = Field(default=1, ge=1, le=20)


class EvalActorsRequest(BaseModel):
    customers: list[EvalCustomerInput] = Field(default_factory=list, max_length=50)
    restaurants: list[EvalRestaurantInput] = Field(default_factory=list, max_length=50)
    riders: list[EvalRiderInput] = Field(default_factory=list, max_length=50)

    @model_validator(mode="after")
    def require_at_least_one_actor(self) -> "EvalActorsRequest":
        if not (self.customers or self.restaurants or self.riders):
            raise ValueError("At least one evaluation actor is required")
        return self


class EvalActor(BaseModel):
    user_id: UUID
    profile_id: UUID
    email: EmailStr
    role: str
    access_token: str
    capacity: int | None = None


class EvalActorsResponse(BaseModel):
    customers: list[EvalActor]
    restaurants: list[EvalActor]
    riders: list[EvalActor]
