from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.utils import db


class Cart(db.Model):
    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        sa.ForeignKey('user.id'), nullable=False, unique=True
    )
    user: Mapped['User'] = relationship(back_populates='cart')

    items: Mapped[list['CartItem']] = relationship(
        back_populates='cart', cascade='all, delete-orphan'
    )

    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime, nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime, nullable=False, default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

