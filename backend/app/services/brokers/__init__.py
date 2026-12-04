"""Modular broker integration layer.

Each broker implements `BrokerAdapter`. The registry maps a broker key to an
adapter class, so adding Zerodha/Upstox/Angel One means adding one module and
one registry entry; nothing in the sync or order services changes.
"""
from app.services.brokers.base import (  # noqa: F401
    BrokerAdapter,
    BrokerAuthError,
    BrokerCapabilities,
    BrokerError,
    BrokerRateLimited,
    BrokerUnavailable,
    NormalizedHolding,
    NormalizedMargin,
    NormalizedOrder,
    NormalizedPosition,
    NormalizedTrade,
    OrderRequest,
)
from app.services.brokers.registry import get_adapter_class, list_brokers  # noqa: F401
