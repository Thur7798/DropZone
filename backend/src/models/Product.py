from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.utils import db


class Product(db.Model):
    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True)
    name: Mapped[str] = mapped_column(sa.String(150), nullable=False)
    description: Mapped[str] = mapped_column(sa.Text, nullable=False)
    price: Mapped[float] = mapped_column(sa.Numeric(10, 2), nullable=False)
    stock: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime, nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    file_id: Mapped[int] = mapped_column(
    sa.ForeignKey("file.id"), nullable=False, unique=True
    )
    image: Mapped["File"] = relationship()

    user_id: Mapped[int] = mapped_column(
        sa.ForeignKey("user.id"), nullable=False
    )
    user: Mapped["User"] = relationship(back_populates="products")