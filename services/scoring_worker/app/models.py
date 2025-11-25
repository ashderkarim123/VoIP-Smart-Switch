from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Carrier(Base):
    __tablename__ = "carriers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    sip_uri: Mapped[str] = mapped_column(String(255), nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=100)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    max_daily_calls: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    metrics: Mapped["CarrierMetric"] = relationship("CarrierMetric", back_populates="carrier")


class Dispatcher(Base):
    __tablename__ = "dispatcher"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    setid: Mapped[int] = mapped_column(Integer, default=1)
    destination: Mapped[str] = mapped_column(String(255), nullable=False)
    flags: Mapped[int] = mapped_column(Integer, default=0)
    attrs: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(String(255))


class CallEvent(Base):
    __tablename__ = "call_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    carrier_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("carriers.id"))
    call_id: Mapped[str | None] = mapped_column(String(64))
    dst: Mapped[str | None] = mapped_column(String(32))
    sip_code: Mapped[int | None] = mapped_column(Integer)
    sip_reason: Mapped[str | None] = mapped_column(String(128))
    start_ts: Mapped[datetime | None] = mapped_column(DateTime)
    end_ts: Mapped[datetime | None] = mapped_column(DateTime)
    duration_seconds: Mapped[int | None] = mapped_column(Integer)
    answered: Mapped[bool | None] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class CarrierMetric(Base):
    __tablename__ = "carrier_metrics"

    carrier_id: Mapped[int] = mapped_column(Integer, ForeignKey("carriers.id"), primary_key=True)
    window_start: Mapped[datetime | None] = mapped_column(DateTime)
    calls_total: Mapped[int] = mapped_column(Integer, default=0)
    calls_answered: Mapped[int] = mapped_column(Integer, default=0)
    calls_failed: Mapped[int] = mapped_column(Integer, default=0)
    asr: Mapped[float] = mapped_column(Float, default=0.0)
    acd: Mapped[float] = mapped_column(Float, default=0.0)
    fail_rate: Mapped[float] = mapped_column(Float, default=0.0)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    carrier: Mapped[Carrier] = relationship("Carrier", back_populates="metrics")
