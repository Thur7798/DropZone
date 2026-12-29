from functools import wraps
from http import HTTPStatus

from flask_jwt_extended import JWTManager, get_jwt_identity
from flask_migrate import Migrate
from sqlalchemy.orm import DeclarativeBase
from flask_sqlalchemy import SQLAlchemy

class Base(DeclarativeBase):
    pass

db = SQLAlchemy(model_class=Base)
jwt = JWTManager()
migrate = Migrate()

def requires_roles(*roles):
    """Restrict a route to users with one of the supplied role names."""

    def wrapper(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            from src.models.User import User  # import aqui evita o ciclo

            user_id = int(get_jwt_identity())
            user = db.session.get(User, user_id)

            if user is None:
                return {"message": "User not found"}, HTTPStatus.NOT_FOUND

            if user.role is None or user.role.name not in roles:
                return {"message": "Access denied"}, HTTPStatus.FORBIDDEN

            return f(*args, **kwargs)

        return wrapped

    return wrapper

import re

def is_valid_email(email):
    pattern = r'^[\w.+-]+@[\w-]+\.[\w.-]+$'
    return re.match(pattern, email) is not None