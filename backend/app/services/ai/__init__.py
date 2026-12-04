"""AI investment assistant.

Design principles:
* The model never computes financial numbers; it narrates numbers produced by
  the analytics engine, which are passed in as structured context.
* Every answer carries `sources` (which analytics functions / data were used)
  and a `kind` tag (fact | estimate | interpretation) so the UI can label it.
* Sending portfolio data to an external provider requires `user.ai_consent`.
  Without consent (or without API keys) the deterministic local engine answers.
"""
from app.services.ai.service import AIService  # noqa: F401
