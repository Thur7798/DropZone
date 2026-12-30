from datetime import datetime
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.utils import db


class Payment(db.Model):
    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(
        sa.ForeignKey('order.id'), nullable=False
    )
    order: Mapped['Order'] = relationship()

    provider: Mapped[str] = mapped_column(
        sa.String(50), nullable=False, default='mercado_pago'
    )
    mercado_pago_order_id: Mapped[str | None] = mapped_column(
        sa.String(100), nullable=True
    )
    payment_id: Mapped[str | None] = mapped_column(
        sa.String(100), nullable=True
    )
    status: Mapped[str] = mapped_column(
        sa.String(30), nullable=False, default='pending'
    )
    amount: Mapped[Decimal] = mapped_column(
        sa.Numeric(10, 2), nullable=False
    )
    payment_url: Mapped[str | None] = mapped_column(
        sa.String(2048), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime, nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime, nullable=False, default=datetime.utcnow,
        onupdate=datetime.utcnow
    )
