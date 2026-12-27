"""Idempotent Celery worker tasks using synchronous database sessions."""

from datetime import datetime, timedelta, timezone
import json
from math import asin, cos, radians, sin, sqrt
import uuid

from redis import Redis
from sqlalchemy import select

from app.core.config import get_settings
from app.db.sync_session import SyncSessionLocal
from app.models.auth import Restaurant, Rider
from app.models.orders import DispatchAssignment, Order, OutboxEvent, RiderOffer
from app.workers.celery_app import celery_app

settings = get_settings()
worker_redis = Redis.from_url(settings.redis_url, decode_responses=True)


def _haversine_km(latitude1: float, longitude1: float, latitude2: float, longitude2: float) -> float:
    lat1, lat2, lon1, lon2 = map(radians, [latitude1, latitude2, longitude1, longitude2])
    delta_lat = lat2 - lat1
    delta_lon = lon2 - lon1
    value = sin(delta_lat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(delta_lon / 2) ** 2
    return 6371 * 2 * asin(sqrt(value))


@celery_app.task(name="system.heartbeat")
def heartbeat() -> dict[str, str]:
    return {"status": "ok"}


@celery_app.task(name="dispatch.expire_offers")
def expire_offers() -> dict[str, int]:
    now = datetime.now(timezone.utc)
    with SyncSessionLocal() as session:
        offers = session.scalars(
            select(RiderOffer).where(
                RiderOffer.status == "PENDING",
                RiderOffer.expires_at <= now,
            )
        ).all()
        for offer in offers:
            offer.status = "EXPIRED"
        session.commit()
        return {"expired": len(offers)}


@celery_app.task(name="dispatch.sweep_offline_riders")
def sweep_offline_riders() -> dict[str, int]:
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=settings.rider_offline_after_seconds)
    with SyncSessionLocal() as session:
        stale_riders = session.scalars(
            select(Rider).where(
                Rider.is_online.is_(True),
                Rider.last_ping_at.is_not(None),
                Rider.last_ping_at <= cutoff,
            )
        ).all()
        offline_events = []
        for rider in stale_riders:
            rider.is_online = False
            worker_redis.zrem("riders:geo", str(rider.id))
            worker_redis.delete(f"riders:last_seen:{rider.id}")
            assignments = session.scalars(
                select(DispatchAssignment).where(
                    DispatchAssignment.rider_id == rider.id,
                    DispatchAssignment.status.in_(["assigned", "picked_up"]),
                )
            ).all()
            for assignment in assignments:
                offline_events.append({
                    "channel": f"order:{assignment.order_id}:events",
                    "message": json.dumps({
                        "id": str(uuid.uuid4()),
                        "event_type": "rider.location",
                        "payload": {
                            "order_id": str(assignment.order_id),
                            "rider_id": str(rider.id),
                            "latitude": rider.latitude,
                            "longitude": rider.longitude,
                            "sampled_at": rider.last_ping_at.isoformat() if rider.last_ping_at else None,
                            "is_online": False,
                            "eta_minutes": assignment.eta_minutes,
                        },
                    }),
                })
        session.commit()
        for event in offline_events:
            worker_redis.publish(event["channel"], event["message"])
        return {"offline": len(stale_riders)}


@celery_app.task(name="dispatch.ready_orders")
def dispatch_ready_orders() -> dict[str, int]:
    now = datetime.now(timezone.utc)
    created = 0
    with SyncSessionLocal() as session:
        ready_orders = session.scalars(
            select(Order).where(
                Order.status == "READY",
                Order.payment_status == "SUCCEEDED",
            )
        ).all()
        for order in ready_orders:
            assignment = session.scalar(
                select(DispatchAssignment).where(
                    DispatchAssignment.order_id == order.id,
                    DispatchAssignment.status.in_(["assigned", "picked_up"]),
                )
            )
            if assignment is not None:
                continue

            existing_pending = session.scalar(
                select(RiderOffer).where(
                    RiderOffer.order_id == order.id,
                    RiderOffer.status == "PENDING",
                    RiderOffer.expires_at > now,
                )
            )
            if existing_pending is not None:
                continue

            restaurant = session.get(Restaurant, order.restaurant_id)
            if restaurant is None:
                continue

            riders = session.scalars(
                select(Rider).where(
                    Rider.is_online.is_(True),
                    Rider.last_ping_at.is_not(None),
                    Rider.last_ping_at >= now - timedelta(seconds=settings.rider_offline_after_seconds),
                )
            ).all()
            eligible = []
            for rider in riders:
                if rider.latitude is None or rider.longitude is None:
                    continue
                active = session.scalars(
                    select(DispatchAssignment).where(
                        DispatchAssignment.rider_id == rider.id,
                        DispatchAssignment.status.in_(["assigned", "picked_up"]),
                    )
                ).all()
                if len(active) >= rider.capacity:
                    continue
                distance = _haversine_km(
                    restaurant.latitude,
                    restaurant.longitude,
                    rider.latitude,
                    rider.longitude,
                )
                eligible.append((distance, rider))
            if not eligible:
                continue

            _distance, rider = sorted(eligible, key=lambda row: row[0])[0]
            offer = RiderOffer(
                order_id=order.id,
                rider_id=rider.id,
                status="PENDING",
                expires_at=now + timedelta(seconds=settings.offer_ttl_seconds),
            )
            session.add(offer)
            session.flush()
            worker_redis.publish(
                f"order:{order.id}:events",
                json.dumps({
                    "id": str(offer.id),
                    "event_type": "dispatch.offer_created",
                    "payload": {
                        "order_id": str(order.id),
                        "rider_id": str(rider.id),
                        "expires_at": offer.expires_at.isoformat(),
                    },
                }),
            )
            created += 1
        session.commit()
        return {"offers_created": created}


@celery_app.task(name="dispatch.relay_outbox")
def relay_outbox() -> dict[str, int]:
    with SyncSessionLocal() as session:
        events = session.scalars(
            select(OutboxEvent).where(
                OutboxEvent.published_at.is_(None)
            ).order_by(OutboxEvent.created_at)
        ).all()
        count = 0
        for event in events:
            payload = event.payload or {}
            if event.event_type == "order.ready":
                celery_app.send_task("dispatch.ready_orders")
            if event.event_type == "order.status_changed":
                worker_redis.publish(
                    f"order:{payload['order_id']}:events",
                    json.dumps({
                        "id": payload["event_id"],
                        "event_type": payload["event_type"],
                        "payload": {
                            "status": payload["status"],
                            "created_at": payload.get("created_at"),
                        },
                    }),
                )
            worker_redis.publish(
                f"outbox:{event.event_type}",
                json.dumps(payload),
            )
            event.published_at = datetime.now(timezone.utc)
            count += 1
        session.commit()
        return {"published": count}
