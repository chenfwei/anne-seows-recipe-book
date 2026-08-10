"""Authentication helpers."""

from extensions import db
from models.user import ROLE_ADMIN, ROLE_FAMILY, User


def create_user(email: str, password: str, role: str = ROLE_FAMILY, must_change_password: bool = False) -> User:
    """Create a new authorised user with a hashed password."""
    user = User(
        email=User.normalise_email(email),
        role=role,
        is_active=True,
        must_change_password=must_change_password,
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return user


def bootstrap_admin_from_env() -> User | None:
    """Create the first administrator from environment variables if no users exist."""
    import os

    if User.query.count() > 0:
        return None

    email = os.environ.get("ADMIN_EMAIL", "").strip()
    password = os.environ.get("ADMIN_INITIAL_PASSWORD", "").strip()
    if not email or not password:
        return None

    return create_user(
        email=email,
        password=password,
        role=ROLE_ADMIN,
        must_change_password=True,
    )
