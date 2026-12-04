from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, gen_uuid


class Holding(Base, TimestampMixin):
    """Current position per user per instrument. Rebuilt from transactions + broker sync."""

    __tablename__ = "holdings"
    __table_args__ = (
        UniqueConstraint("user_id", "instrument_id", "is_demo", name="uq_holding_user_instrument_mode"),
        Index("ix_holding_user_mode", "user_id", "is_demo"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    broker_connection_id: Mapped[str | None] = mapped_column(
        ForeignKey("broker_connections.id", ondelete="SET NULL")
    )
    instrument_id: Mapped[str] = mapped_column(ForeignKey("instruments.id", ondelete="RESTRICT"), index=True)
    quantity: Mapped[float] = mapped_column(Float, default=0)
    average_price: Mapped[float] = mapped_column(Float, default=0)
    invested_amount: Mapped[float] = mapped_column(Float, default=0)
    current_price: Mapped[float] = mapped_column(Float, default=0)
    previous_close: Mapped[float] = mapped_column(Float, default=0)
    source: Mapped[str] = mapped_column(String(20), default="demo")  # broker | import | manual | demo | paper
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    first_buy_date: Mapped[date | None] = mapped_column(Date)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    meta: Mapped[dict] = mapped_column(JSON, default=dict)

    instrument = relationship("Instrument", lazy="joined")

    @property
    def current_value(self) -> float:
        return round(self.quantity * self.current_price, 2)

    @property
    def unrealized_pnl(self) -> float:
        return round(self.current_value - self.invested_amount, 2)

    @property
    def unrealized_pnl_pct(self) -> float:
        return round(self.unrealized_pnl / self.invested_amount * 100, 2) if self.invested_amount else 0.0

    @property
    def day_change(self) -> float:
        return round((self.current_price - self.previous_close) * self.quantity, 2) if self.previous_close else 0.0

    @property
    def day_change_pct(self) -> float:
        if not self.previous_close:
            return 0.0
        return round((self.current_price - self.previous_close) / self.previous_close * 100, 2)


class Transaction(Base, TimestampMixin):
    __tablename__ = "transactions"
    __table_args__ = (
        UniqueConstraint("user_id", "dedupe_hash", name="uq_transaction_dedupe"),
        Index("ix_transaction_user_date", "user_id", "trade_date"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    instrument_id: Mapped[str] = mapped_column(ForeignKey("instruments.id", ondelete="RESTRICT"), index=True)
    txn_type: Mapped[str] = mapped_column(String(20))  # buy | sell | sip | dividend | split | bonus | fee | redeem
    quantity: Mapped[float] = mapped_column(Float, default=0)
    price: Mapped[float] = mapped_column(Float, default=0)
    amount: Mapped[float] = mapped_column(Float, default=0)  # gross cash flow, positive
    fees: Mapped[float] = mapped_column(Float, default=0)
    taxes: Mapped[float] = mapped_column(Float, default=0)
    trade_date: Mapped[date] = mapped_column(Date, index=True)
    source: Mapped[str] = mapped_column(String(20), default="demo")  # broker | csv | cas | manual | demo | paper
    external_id: Mapped[str | None] = mapped_column(String(80))
    dedupe_hash: Mapped[str] = mapped_column(String(64))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[str | None] = mapped_column(Text)

    instrument = relationship("Instrument", lazy="joined")


class PortfolioSnapshot(Base):
    """One row per user per day; backbone of performance charts and XIRR."""

    __tablename__ = "portfolio_snapshots"
    __table_args__ = (UniqueConstraint("user_id", "snapshot_date", "is_demo", name="uq_snapshot_user_date_mode"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    snapshot_date: Mapped[date] = mapped_column(Date, index=True)
    invested: Mapped[float] = mapped_column(Float, default=0)
    value: Mapped[float] = mapped_column(Float, default=0)
    cash: Mapped[float] = mapped_column(Float, default=0)
    realized_pnl: Mapped[float] = mapped_column(Float, default=0)
    net_cash_flow: Mapped[float] = mapped_column(Float, default=0)  # inflow(+)/outflow(-) that day
    benchmark_nifty: Mapped[float | None] = mapped_column(Float)
    benchmark_sensex: Mapped[float | None] = mapped_column(Float)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    breakdown: Mapped[dict] = mapped_column(JSON, default=dict)


class SIP(Base, TimestampMixin):
    __tablename__ = "sips"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    instrument_id: Mapped[str] = mapped_column(ForeignKey("instruments.id", ondelete="RESTRICT"))
    amount: Mapped[float] = mapped_column(Float)
    frequency: Mapped[str] = mapped_column(String(20), default="monthly")
    day_of_month: Mapped[int] = mapped_column(Integer, default=5)
    next_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active | paused | stopped
    source: Mapped[str] = mapped_column(String(20), default="manual")
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)

    instrument = relationship("Instrument", lazy="joined")


class HealthScoreHistory(Base):
    __tablename__ = "health_score_history"
    __table_args__ = (UniqueConstraint("user_id", "score_date", "is_demo", name="uq_health_user_date_mode"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    score_date: Mapped[date] = mapped_column(Date)
    score: Mapped[float] = mapped_column(Float)
    breakdown: Mapped[dict] = mapped_column(JSON, default=dict)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
