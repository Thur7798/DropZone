import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.utils import db


class Address(db.Model):
    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True)
    zip_code: Mapped[str] = mapped_column(sa.String(9), nullable=False)
    street: Mapped[str] = mapped_column(sa.String(150), nullable=False)
    number: Mapped[str] = mapped_column(sa.String(10), nullable=False)
    complement: Mapped[str | None] = mapped_column(sa.String(100), nullable=True)
    neighborhood: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    city: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    state: Mapped[str] = mapped_column(sa.String(2), nullable=False)
    user_id: Mapped[int] = mapped_column(
        sa.ForeignKey('user.id'), nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="addresses")
