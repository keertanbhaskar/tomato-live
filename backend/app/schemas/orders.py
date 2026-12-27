from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class OrderItemRequest(BaseModel):
    menu_item_id: UUID
    quantity: int = Field(gt=0, le=100)


class CreateOrderRequest(BaseModel):
    restaurant_id: UUID
    address_id: UUID
    items: list[OrderItemRequest] = Field(min_length=1)


class OrderItemResponse(BaseModel):
    id: UUID
    menu_item_id: UUID
    name: str
    quantity: int
    unit_price_paise: int


class OrderResponse(BaseModel):
    id: UUID
    customer_id: UUID
    restaurant_id: UUID
    address_id: UUID
    status: str
    payment_status: str
    subtotal_paise: int
    tax_paise: int
    delivery_fee_paise: int
    total: int
    total_paise: int
    items: list[OrderItemResponse]
    review: dict | None = None
    created_at: datetime
    updated_at: datetime


class OrderStatusResponse(BaseModel):
    id: UUID
    status: str
    payment_status: str
    total: int
    total_paise: int
    updated_at: datetime


class OrderStatusUpdateRequest(BaseModel):
    status: Literal["ACCEPTED", "READY", "PICKED_UP", "DELIVERED", "CANCELLED"]
    reason: str | None = Field(default=None, min_length=1, max_length=500)


class MockPaymentRequest(BaseModel):
    outcome: Literal["success", "failure"] = "success"


class CancelOrderRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)
