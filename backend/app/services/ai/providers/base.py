from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


class ProviderError(Exception):
    pass


@dataclass
class AIResponse:
    content: str
    model: str
    provider: str
    input_tokens: int = 0
    output_tokens: int = 0
    refused: bool = False
    meta: dict = field(default_factory=dict)


class AIProvider(ABC):
    key: str = "base"

    @abstractmethod
    def available(self) -> bool: ...

    @abstractmethod
    def complete(self, system: str, messages: list[dict], max_tokens: int = 1500) -> AIResponse:
        """messages: [{"role": "user"|"assistant", "content": str}]"""
