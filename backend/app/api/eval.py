import secrets

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import create_access_token, hash_password
from app.db.session import get_session
from app.models.auth import Customer, Restaurant, Rider, User
from app.schemas.eval import EvalActor, EvalActorsRequest, EvalActorsResponse

router = APIRouter(prefix="/api/eval", tags=["evaluation"])


@router.post(
    "/actors",
    status_code=status.HTTP_201_CREATED,
    response_model=EvalActorsResponse,
)
async def create_eval_actors(
    payload: EvalActorsRequest,
    session: AsyncSession = Depends(get_session),
) -> EvalActorsResponse:
    settings = get_settings()
    if not settings.enable_eval_actors or settings.environment != "evaluation":
        raise AppError(404, "not_found", "Evaluation actor generation is disabled")

    inputs = [
        *((spec, "customer") for spec in payload.customers),
        *((spec, "restaurant") for spec in payload.restaurants),
        *((spec, "rider") for spec in payload.riders),
    ]
    emails = [str(spec.email).lower() for spec, _role in inputs]
    if len(emails) != len(set(emails)):
        raise AppError(422, "validation_error", "Actor emails must be unique")
    if emails:
        existing = (
            await session.scalars(select(User.email).where(User.email.in_(emails)))
        ).all()
        if existing:
            raise AppError(409, "conflict", "An evaluation actor email is already registered")

    actors: dict[str, list[EvalActor]] = {
        "customer": [],
        "restaurant": [],
        "rider": [],
    }
    try:
        for spec, role in inputs:
            user = User(
                email=str(spec.email).lower(),
                password_hash=hash_password(secrets.token_urlsafe(32)),
                role=role,
            )
            session.add(user)
            await session.flush()

            if role == "customer":
                profile = Customer(user_id=user.id, name=spec.name)
            elif role == "restaurant":
                profile = Restaurant(
                    user_id=user.id,
                    name=spec.name,
                    latitude=spec.latitude,
                    longitude=spec.longitude,
                )
            else:
                profile = Rider(
                    user_id=user.id,
                    name=spec.name,
                    capacity=spec.capacity,
                    is_online=False,
                )
            session.add(profile)
            await session.flush()
            actors[role].append(EvalActor(
                user_id=user.id,
                profile_id=profile.id,
                email=user.email,
                role=role,
                access_token=create_access_token(user),
                capacity=profile.capacity if role == "rider" else None,
            ))
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise AppError(409, "conflict", "An evaluation actor email is already registered") from exc

    return EvalActorsResponse(
        customers=actors["customer"],
        restaurants=actors["restaurant"],
        riders=actors["rider"],
    )
