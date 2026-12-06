from datetime import datetime
from sqlalchemy import DateTime, ForeignKey,Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column
from decimal import Decimal

from app.database import Base

class Purchase(Base):
    __tablename__ = "purchases"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "course_id",
            name="uq_user_course_purchase"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"),nullable=False)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"),nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2),nullable=False)
    status: Mapped[str] = mapped_column(String(20),default="pending",nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),server_default=func.now(),nullable=False)
