from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, gen_uuid


class Order(Base, TimestampMixin):
    """Paper and live orders share one table; `mode` separates them."""

    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("user_id", "idempotency_key", name="uq_order_idempotency"),
        Index("ix_order_user_mode_created", "user_id", "mode", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    broker_connection_id: Mapped[str | None] = mapped_column(
        ForeignKey("broker_connections.id", ondelete="SET NULL")
    )
    instrument_id: Mapped[str] = mapped_column(ForeignKey("instruments.id", ondelete="RESTRICT"))
    mode: Mapped[str] = mapped_column(String(10))  # paper | live
    side: Mapped[str] = mapped_column(String(4))  # BUY | SELL
    order_type: Mapped[str] = mapped_column(String(10), default="MARKET")  # MARKET | LIMIT | SL | SL_M
    product: Mapped[str] = mapped_column(String(10), default="CNC")
    validity: Mapped[str] = mapped_column(String(10), default="DAY")
    quantity: Mapped[int] = mapped_column(Integer)
    price: Mapped[float | None] = mapped_column(Float)
    trigger_price: Mapped[float | None] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(30), default="NEW")
    filled_quantity: Mapped[int] = mapped_column(Integer, default=0)
    average_fill_price: Mapped[float | None] = mapped_column(Float)
    broker_order_id: Mapped[str | None] = mapped_column(String(64), index=True)
    reference_id: Mapped[str | None] = mapped_column(String(32))
    idempotency_key: Mapped[str] = mapped_column(String(64))
    preview: Mapped[dict] = mapped_column(JSON, default=dict)  # charges, margin, risk checks at placement
    remark: Mapped[str | None] = mapped_column(Text)
    confirmed_by_user: Mapped[bool] = mapped_column(Boolean, default=False)
    placed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    instrument = relationship("Instrument", lazy="joined")


class RebalanceProposal(Base, TimestampMixin):
    __tablename__ = "rebalance_proposals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120), default="Rebalance")
    target_allocation: Mapped[dict] = mapped_column(JSON, default=dict)
    current_allocation: Mapped[dict] = mapped_column(JSON, default=dict)
    trades: Mapped[list] = mapped_column(JSON, default=list)
    estimated_charges: Mapped[float] = mapped_column(Float, default=0)
    estimated_tax: Mapped[float] = mapped_column(Float, default=0)
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft | applied_paper | archived
    rationale: Mapped[str] = mapped_column(Text, default="")
