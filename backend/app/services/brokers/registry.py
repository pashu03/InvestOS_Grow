from __future__ import annotations

from app.services.brokers.base import BrokerAdapter

_REGISTRY: dict[str, type[BrokerAdapter]] = {}
_LOADED = False


def register(cls: type[BrokerAdapter]) -> type[BrokerAdapter]:
    _REGISTRY[cls.key] = cls
    return cls


def get_adapter_class(key: str) -> type[BrokerAdapter]:
    _ensure_loaded()
    if key not in _REGISTRY:
        raise KeyError(f"Unknown broker '{key}'")
    return _REGISTRY[key]


def list_brokers() -> list[dict]:
    _ensure_loaded()
    rows = []
    for key, cls in _REGISTRY.items():
        rows.append(
            {
                "key": key,
                "name": cls.display_name,
                "available": getattr(cls, "available", True),
                "auth_methods": getattr(cls, "auth_methods", ["api_secret"]),
                "capabilities": cls.capabilities.as_dict(),
            }
        )
    return rows


def _ensure_loaded() -> None:
    global _LOADED
    if _LOADED:
        return
    _LOADED = True
    # Import side-effects register adapters.
    from app.services.brokers import groww, placeholders  # noqa: F401
