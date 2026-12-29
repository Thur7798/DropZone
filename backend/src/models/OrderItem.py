from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.utils import db


class OrderItem(db.Model):
    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(
        sa.ForeignKey('order.id'), nullable=False
    )
    product_id: Mapped[int] = mapped_column(
        sa.ForeignKey('product.id'), nullable=False
    )
    quantity: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(
        sa.Numeric(10, 2), nullable=False
    )
    subtotal: Mapped[Decimal] = mapped_column(
        sa.Numeric(10, 2), nullable=False
    )

    order: Mapped['Order'] = relationship(back_populates='items')
    product: Mapped['Product'] = relationship()
