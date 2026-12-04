from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, gen_uuid


class Instrument(Base, TimestampMixin):
    """Anything that can be held: stock, ETF, mutual fund scheme, index."""

    __tablename__ = "instruments"
    __table_args__ = (
        UniqueConstraint("exchange", "symbol", name="uq_instrument_exchange_symbol"),
        Index("ix_instrument_name", "name"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    symbol: Mapped[str] = mapped_column(String(40), index=True)
    exchange: Mapped[str] = mapped_column(String(10), default="NSE")  # NSE | BSE | MF | INDEX
    isin: Mapped[str | None] = mapped_column(String(20), index=True)
    name: Mapped[str] = mapped_column(String(200))
    instrument_type: Mapped[str] = mapped_column(String(20), default="EQ")  # EQ | ETF | MF | INDEX
    asset_class: Mapped[str] = mapped_column(String(20), default="equity")  # equity | mutual_fund | etf | gold | debt | cash
    sector: Mapped[str | None] = mapped_column(String(60))
    industry: Mapped[str | None] = mapped_column(String(80))
    market_cap_category: Mapped[str | None] = mapped_column(String(20))  # large | mid | small
    groww_symbol: Mapped[str | None] = mapped_column(String(60))
    exchange_token: Mapped[str | None] = mapped_column(String(30))
    lot_size: Mapped[int] = mapped_column(Integer, default=1)
    meta: Mapped[dict] = mapped_column(JSON, default=dict)  # fundamentals, beta, etc.

    price_bars: Mapped[list["PriceBar"]] = relationship(back_populates="instrument", cascade="all, delete-orphan")


class PriceBar(Base):
    __tablename__ = "price_bars"
    __table_args__ = (UniqueConstraint("instrument_id", "bar_date", name="uq_pricebar_instrument_date"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    instrument_id: Mapped[str] = mapped_column(ForeignKey("instruments.id", ondelete="CASCADE"), index=True)
    bar_date: Mapped[date] = mapped_column(Date, index=True)
    open: Mapped[float] = mapped_column(Float)
    high: Mapped[float] = mapped_column(Float)
    low: Mapped[float] = mapped_column(Float)
    close: Mapped[float] = mapped_column(Float)
    volume: Mapped[float] = mapped_column(Float, default=0)
    source: Mapped[str] = mapped_column(String(20), default="demo")

    instrument: Mapped[Instrument] = relationship(back_populates="price_bars")


class MutualFundScheme(Base, TimestampMixin):
    __tablename__ = "mf_schemes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    instrument_id: Mapped[str] = mapped_column(ForeignKey("instruments.id", ondelete="CASCADE"), unique=True)
    scheme_code: Mapped[str] = mapped_column(String(20), index=True)
    amc: Mapped[str] = mapped_column(String(100), default="")
    category: Mapped[str] = mapped_column(String(60), default="")
    plan: Mapped[str] = mapped_column(String(20), default="Direct")
    option: Mapped[str] = mapped_column(String(20), default="Growth")
    nav: Mapped[float] = mapped_column(Float, default=0)
    nav_date: Mapped[date | None] = mapped_column(Date)
    expense_ratio: Mapped[float | None] = mapped_column(Float)
    aum_crore: Mapped[float | None] = mapped_column(Float)
    risk_label: Mapped[str | None] = mapped_column(String(30))
    benchmark: Mapped[str | None] = mapped_column(String(80))

    instrument = relationship("Instrument", lazy="joined")
    constituents: Mapped[list["MutualFundConstituent"]] = relationship(
        back_populates="scheme", cascade="all, delete-orphan"
    )


class MutualFundConstituent(Base):
    __tablename__ = "mf_constituents"
    __table_args__ = (UniqueConstraint("scheme_id", "constituent_isin", name="uq_mf_constituent"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    scheme_id: Mapped[str] = mapped_column(ForeignKey("mf_schemes.id", ondelete="CASCADE"), index=True)
    constituent_isin: Mapped[str] = mapped_column(String(20))
    constituent_name: Mapped[str] = mapped_column(String(200))
    sector: Mapped[str | None] = mapped_column(String(60))
    weight_pct: Mapped[float] = mapped_column(Float)
    as_of: Mapped[date | None] = mapped_column(Date)

    scheme: Mapped[MutualFundScheme] = relationship(back_populates="constituents")


class CorporateAction(Base):
    __tablename__ = "corporate_actions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    instrument_id: Mapped[str] = mapped_column(ForeignKey("instruments.id", ondelete="CASCADE"), index=True)
    action_type: Mapped[str] = mapped_column(String(20))  # dividend | split | bonus | buyback | rights
    ex_date: Mapped[date] = mapped_column(Date, index=True)
    record_date: Mapped[date | None] = mapped_column(Date)
    details: Mapped[dict] = mapped_column(JSON, default=dict)  # ratio, amount per share, etc.
    source: Mapped[str] = mapped_column(String(20), default="demo")

    instrument = relationship("Instrument", lazy="joined")


class NewsArticle(Base):
    __tablename__ = "news_articles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    title: Mapped[str] = mapped_column(String(300))
    source: Mapped[str] = mapped_column(String(80))
    url: Mapped[str | None] = mapped_column(String(500))
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    summary: Mapped[str] = mapped_column(Text, default="")
    sentiment: Mapped[float | None] = mapped_column(Float)  # -1 .. 1
    sentiment_label: Mapped[str | None] = mapped_column(String(10))
    tickers: Mapped[list] = mapped_column(JSON, default=list)
    sectors: Mapped[list] = mapped_column(JSON, default=list)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)
