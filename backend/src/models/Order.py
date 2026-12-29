from datetime import datetime
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.utils import db


class Order(db.Model):
    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True)

    buyer_id: Mapped[int] = mapped_column(
        sa.ForeignKey('user.id'), nullable=False
    )
    seller_id: Mapped[int] = mapped_column(
        sa.ForeignKey('user.id'), nullable=False
    )
    buyer: Mapped['User'] = relationship(foreign_keys=[buyer_id])
    seller: Mapped['User'] = relationship(foreign_keys=[seller_id])

    status: Mapped[str] = mapped_column(
        sa.String(30), nullable=False, default='pending'
    )
    total_amount: Mapped[Decimal] = mapped_column(
        sa.Numeric(10, 2), nullable=False
    )
    shipping_cost: Mapped[Decimal] = mapped_column(
        sa.Numeric(10, 2), nullable=False, default=Decimal('0.00')
    )
    tracking_code: Mapped[str | None] = mapped_column(
        sa.String(100), nullable=True
    )

    # Endereço copiado para preservar o destino original do pedido.
    zip_code: Mapped[str] = mapped_column(sa.String(9), nullable=False)
    street: Mapped[str] = mapped_column(sa.String(150), nullable=False)
    number: Mapped[str] = mapped_column(sa.String(10), nullable=False)
    complement: Mapped[str | None] = mapped_column(sa.String(100), nullable=True)
    neighborhood: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    city: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    state: Mapped[str] = mapped_column(sa.String(2), nullable=False)

    items: Mapped[list['OrderItem']] = relationship(
        back_populates='order', cascade='all, delete-orphan'
    )

    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime, nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime, nullable=False, default=datetime.utcnow,
        onupdate=datetime.utcnow
    )
