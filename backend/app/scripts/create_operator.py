"""Create a privileged operator account from an interactive shell."""

import argparse
import getpass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.security import hash_password
from app.db.sync_session import SyncSessionLocal, sync_engine
from app.models.auth import Restaurant, Rider, User


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True)
    parser.add_argument("--role", choices=("admin", "restaurant", "rider"), required=True)
    parser.add_argument("--name", default="")
    parser.add_argument("--capacity", type=int, default=1)
    parser.add_argument("--latitude", type=float)
    parser.add_argument("--longitude", type=float)
    args = parser.parse_args()

    if args.capacity < 1 or args.capacity > 20:
        parser.error("--capacity must be between 1 and 20")
    if args.role in {"restaurant", "rider"} and not args.name.strip():
        parser.error("--name is required when creating a restaurant or rider")
    if args.role == "restaurant" and (args.latitude is None or args.longitude is None):
        parser.error("--latitude and --longitude are required when creating a restaurant")
    if args.latitude is not None and not -90 <= args.latitude <= 90:
        parser.error("--latitude must be between -90 and 90")
    if args.longitude is not None and not -180 <= args.longitude <= 180:
        parser.error("--longitude must be between -180 and 180")

    password = getpass.getpass("Password (minimum 16 characters): ")
    confirmation = getpass.getpass("Confirm password: ")
    if len(password) < 16:
        parser.error("Password must be at least 16 characters")
    if password != confirmation:
        parser.error("Passwords do not match")

    email = args.email.strip().lower()
    try:
        with SyncSessionLocal() as session:
            existing = session.scalar(select(User.id).where(User.email == email))
            if existing is not None:
                parser.error("An account with that email already exists")

            user = User(email=email, password_hash=hash_password(password), role=args.role)
            session.add(user)
            session.flush()
            if args.role == "rider":
                session.add(Rider(
                    user_id=user.id,
                    name=args.name.strip(),
                    capacity=args.capacity,
                    is_online=False,
                ))
            elif args.role == "restaurant":
                session.add(Restaurant(
                    user_id=user.id,
                    name=args.name.strip(),
                    latitude=args.latitude,
                    longitude=args.longitude,
                    is_active=False,
                ))
            session.commit()
    except IntegrityError:
        parser.error("The operator account could not be created; verify the email is unique")
    finally:
        sync_engine.dispose()

    print(f"Created {args.role} operator account {email}.")


if __name__ == "__main__":
    main()
