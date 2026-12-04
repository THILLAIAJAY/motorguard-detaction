"""User ORM model for RBAC authentication."""

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin, UserRole


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Application user with role-based access control (admin, engineer, operator)."""

    __tablename__ = "users"
    __table_args__ = (
        sa.CheckConstraint(
            "role IN ('admin', 'engineer', 'operator')",
            name="valid_user_role",
        ),
    )

    username: Mapped[str] = mapped_column(sa.String(64), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(sa.String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(sa.String(128), nullable=False)
    hashed_password: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    role: Mapped[str] = mapped_column(
        sa.String(24),
        nullable=False,
        default=UserRole.OPERATOR.value,
        server_default=UserRole.OPERATOR.value,
    )
    is_active: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=True, server_default=sa.true()
    )
    last_login_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    assigned_work_orders = relationship(
        "WorkOrder",
        foreign_keys="WorkOrder.assignee_id",
        back_populates="assignee",
    )
    audit_logs = relationship("AuditLog", back_populates="user")
