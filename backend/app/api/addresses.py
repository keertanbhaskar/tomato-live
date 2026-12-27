from uuid import UUID

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.security import get_current_user
from app.db.session import get_session
from app.models.auth import Customer, User
from app.models.orders import Address, Order

router = APIRouter(prefix="/api/addresses", tags=["addresses"])


class AddressRequest(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    line1: str = Field(min_length=1, max_length=255)
    line2: str | None = Field(default=None, max_length=255)
    city: str = Field(default="Bengaluru", max_length=120)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class AddressResponse(AddressRequest):
    id: UUID


async def get_customer(session: AsyncSession, user: User) -> Customer:
    customer = await session.scalar(select(Customer).where(Customer.user_id == user.id))
    if customer is None:
        raise AppError(403, "forbidden", "Customer profile required")
    return customer


async def get_owned_address(
    session: AsyncSession,
    customer: Customer,
    address_id: UUID,
) -> Address:
    address = await session.scalar(
        select(Address).where(
            Address.id == address_id,
            Address.customer_id == customer.id,
        )
    )
    if address is None:
        raise AppError(404, "not_found", "Address not found")
    return address


@router.get("", response_model=list[AddressResponse])
async def list_addresses(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    if user.role != "customer":
        raise AppError(403, "forbidden", "Customer role required")
    customer = await get_customer(session, user)
    addresses = (await session.scalars(select(Address).where(Address.customer_id == customer.id))).all()
    return [
        {
            "id": str(address.id),
            "label": address.label,
            "line1": address.line1,
            "line2": address.line2,
            "city": address.city,
            "latitude": address.latitude,
            "longitude": address.longitude,
        }
        for address in addresses
    ]


@router.post("", status_code=201, response_model=AddressResponse)
async def create_address(
    payload: AddressRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.role != "customer":
        raise AppError(403, "forbidden", "Customer role required")
    customer = await get_customer(session, user)
    address = Address(customer_id=customer.id, **payload.model_dump())
    session.add(address)
    await session.commit()
    await session.refresh(address)
    return {
        "id": str(address.id),
        "label": address.label,
        "line1": address.line1,
        "line2": address.line2,
        "city": address.city,
        "latitude": address.latitude,
        "longitude": address.longitude,
    }


@router.put("/{address_id}", response_model=AddressResponse)
async def update_address(
    address_id: UUID,
    payload: AddressRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.role != "customer":
        raise AppError(403, "forbidden", "Customer role required")
    customer = await get_customer(session, user)
    address = await get_owned_address(session, customer, address_id)
    referenced_order = await session.scalar(
        select(Order.id).where(Order.address_id == address.id).limit(1)
    )
    if referenced_order is not None:
        raise AppError(409, "address_in_use", "An address used by an order cannot be changed")

    for field, value in payload.model_dump().items():
        setattr(address, field, value)
    await session.commit()
    await session.refresh(address)
    return {
        "id": str(address.id),
        "label": address.label,
        "line1": address.line1,
        "line2": address.line2,
        "city": address.city,
        "latitude": address.latitude,
        "longitude": address.longitude,
    }


@router.delete("/{address_id}", status_code=204)
async def delete_address(
    address_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    if user.role != "customer":
        raise AppError(403, "forbidden", "Customer role required")
    customer = await get_customer(session, user)
    address = await get_owned_address(session, customer, address_id)
    referenced_order = await session.scalar(
        select(Order.id).where(Order.address_id == address.id).limit(1)
    )
    if referenced_order is not None:
        raise AppError(409, "address_in_use", "An address used by an order cannot be deleted")
    await session.delete(address)
    await session.commit()
    return Response(status_code=204)
