"""CAMS / KFintech Consolidated Account Statement (CAS) PDF importer.

Parses the standard detailed CAS layout: for each folio/scheme block it reads
the transaction lines (date, description, amount, units, NAV, balance). The
password (usually PAN) is used only to open the PDF and is never stored.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime

SCHEME_RE = re.compile(r"^([A-Z0-9]{6,12})-(.+?)(?:\s*\(.*\))?\s*(?:-\s*ISIN:\s*([A-Z0-9]{12}))?", re.IGNORECASE)
ISIN_RE = re.compile(r"ISIN:\s*([A-Z]{2}[A-Z0-9]{9}\d)")
TXN_RE = re.compile(
    r"^(\d{2}-[A-Za-z]{3}-\d{4})\s+(.+?)\s+(\(?-?[\d,]+\.\d{2}\)?)\s+(\(?-?[\d,]+\.\d{3}\)?)\s+([\d,]+\.\d{2,4})\s+([\d,]+\.\d{3})\s*$"
)
FOLIO_RE = re.compile(r"Folio No:\s*([\w/ ]+)")


@dataclass
class CASTransaction:
    scheme_name: str
    isin: str | None
    folio: str | None
    trade_date: date
    description: str
    amount: float
    units: float
    nav: float
    txn_type: str


@dataclass
class CASResult:
    transactions: list[CASTransaction] = field(default_factory=list)
    schemes: list[dict] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    investor_name: str | None = None


def _num(s: str) -> float:
    s = s.replace(",", "").strip()
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()")
    v = float(s)
    return -v if neg else v


def _classify(desc: str, amount: float) -> str:
    d = desc.lower()
    if "sip" in d or "systematic" in d:
        return "sip"
    if "redemption" in d or "switch out" in d or "switch-out" in d:
        return "sell"
    if "dividend" in d or "idcw" in d:
        return "dividend"
    if "stt" in d or "stamp" in d or "tax" in d:
        return "fee"
    if "purchase" in d or "switch in" in d or "switch-in" in d or amount > 0:
        return "buy"
    return "sell" if amount < 0 else "buy"


def parse_cas_pdf(content: bytes, password: str | None = None) -> CASResult:
    from pypdf import PdfReader

    result = CASResult()
    try:
        reader = PdfReader(io.BytesIO(content))
        if reader.is_encrypted:
            if not password:
                result.errors.append("This CAS PDF is password protected. Provide the password (usually your PAN).")
                return result
            if not reader.decrypt(password):
                result.errors.append("Incorrect PDF password.")
                return result
        text = "\n".join((p.extract_text() or "") for p in reader.pages)
    except Exception as exc:
        result.errors.append(f"Could not read PDF: {exc}")
        return result

    current_scheme: str | None = None
    current_isin: str | None = None
    current_folio: str | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.lower().startswith("folio no"):
            m = FOLIO_RE.search(line)
            current_folio = m.group(1).strip() if m else None
            continue
        m_isin = ISIN_RE.search(line)
        sm = SCHEME_RE.match(line)
        if sm and ("fund" in line.lower() or "scheme" in line.lower() or m_isin):
            current_scheme = sm.group(2).strip()
            current_isin = m_isin.group(1) if m_isin else sm.group(3)
            if current_scheme and not any(s["name"] == current_scheme for s in result.schemes):
                result.schemes.append({"name": current_scheme, "isin": current_isin, "folio": current_folio})
            continue
        tm = TXN_RE.match(line)
        if tm and current_scheme:
            try:
                d = datetime.strptime(tm.group(1), "%d-%b-%Y").date()
                amount = _num(tm.group(3))
                units = _num(tm.group(4))
                nav = _num(tm.group(5))
                desc = tm.group(2).strip()
                result.transactions.append(
                    CASTransaction(
                        scheme_name=current_scheme, isin=current_isin, folio=current_folio, trade_date=d,
                        description=desc, amount=amount, units=units, nav=nav, txn_type=_classify(desc, amount),
                    )
                )
            except Exception as exc:
                result.errors.append(f"Skipped line '{line[:60]}': {exc}")
    if not result.transactions and not result.errors:
        result.errors.append("No transactions found. Make sure this is a *detailed* CAS, not a summary.")
    return result
