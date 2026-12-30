from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.utils import db


class CartItem(db.Model):
    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True)
    cart_id: Mapped[int] = mapped_column(
        sa.ForeignKey('cart.id'), nullable=False
    )
    product_id: Mapped[int] = mapped_column(
        sa.ForeignKey('product.id'), nullable=False
    )
    quantity: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    added_at: Mapped[datetime] = mapped_column(
        sa.DateTime, nullable=False, default=datetime.utcnow
    )

    cart: Mapped['Cart'] = relationship(back_populates='items')
    product: Mapped['Product'] = relationship()
