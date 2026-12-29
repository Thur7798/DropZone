from datetime import datetime
from src.utils import db
import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

class File(db.Model):
    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True)
    filename: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    stored_name: Mapped[str] = mapped_column(sa.String(255), nullable=False, unique=True)
    path: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    size: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    mime_type: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(sa.DateTime, nullable=False, default=datetime.utcnow)

    user_id: Mapped[int] = mapped_column(sa.ForeignKey("user.id"), nullable=False)
    user: Mapped["User"] = relationship(back_populates="files")

    product: Mapped["Product"] = relationship(back_populates="image")

    def __repr__(self) -> str:
            return f"File(id={self.id!r}, filename={self.filename!r}, stored_name={self.stored_name!r})"