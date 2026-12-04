"""Tolerant CSV / Excel transaction importer.

Accepts Groww order history exports, generic broker statements and our own
template. Column names are matched fuzzily; dates in several formats.
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from datetime import date, datetime

COLUMN_ALIASES = {
    "symbol": ["symbol", "trading_symbol", "stock", "scrip", "ticker", "scheme name", "scheme", "name", "instrument"],
    "isin": ["isin"],
    "type": ["type", "transaction type", "txn type", "side", "buy/sell", "action", "transaction"],
    "quantity": ["quantity", "qty", "units", "shares"],
    "price": ["price", "nav", "rate", "avg price", "average price", "unit price"],
    "amount": ["amount", "value", "total", "net amount"],
    "date": ["date", "trade date", "transaction date", "order date", "execution date", "txn date"],
    "fees": ["fees", "charges", "brokerage", "total charges"],
}

DATE_FORMATS = ["%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d-%b-%Y", "%d %b %Y", "%Y/%m/%d", "%d-%b-%y", "%m/%d/%Y", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"]


@dataclass
class ImportedTransaction:
    symbol: str
    isin: str | None
    txn_type: str
    quantity: float
    price: float
    amount: float
    fees: float
    trade_date: date
    row_number: int


@dataclass
class ImportResult:
    transactions: list[ImportedTransaction]
    errors: list[dict]
    detected_columns: dict


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9/ ]", "", s.strip().lower())


def _map_columns(headers: list[str]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    normalized = {_norm(h): h for h in headers}
    for key, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in normalized:
                mapping[key] = normalized[alias]
                break
    return mapping


def _parse_date(raw: str) -> date | None:
    raw = raw.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    return None


def _parse_num(raw: str) -> float:
    s = str(raw).replace(",", "").replace("₹", "").replace("Rs.", "").strip()
    if s in ("", "-", "NA"):
        return 0.0
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()")
    v = float(s)
    return -v if neg else v


def _parse_type(raw: str) -> str:
    s = raw.strip().lower()
    if s in ("b", "buy", "purchase", "bought", "sip", "systematic investment", "switch in", "switch-in"):
        return "sip" if "sip" in s or "systematic" in s else "buy"
    if s in ("s", "sell", "sold", "redeem", "redemption", "switch out", "switch-out"):
        return "sell"
    if "div" in s:
        return "dividend"
    if "bonus" in s:
        return "bonus"
    if "split" in s:
        return "split"
    return "buy" if "buy" in s else "sell" if "sell" in s else "buy"


def _rows_from_bytes(content: bytes, filename: str) -> tuple[list[str], list[list[str]]]:
    name = filename.lower()
    if name.endswith((".xlsx", ".xlsm", ".xls")):
        from openpyxl import load_workbook

        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        ws = wb.active
        rows = [[("" if c is None else str(c)) for c in r] for r in ws.iter_rows(values_only=True)]
        rows = [r for r in rows if any(x.strip() for x in r)]
        if not rows:
            return [], []
        return rows[0], rows[1:]
    text = content.decode("utf-8-sig", errors="replace")
    reader = csv.reader(io.StringIO(text))
    rows = [r for r in reader if any(x.strip() for x in r)]
    if not rows:
        return [], []
    # Some exports have preamble lines; find the header row containing a date-ish column
    for i, r in enumerate(rows[:10]):
        if _map_columns(r).get("date"):
            return r, rows[i + 1 :]
    return rows[0], rows[1:]


def parse_transactions_csv(content: bytes, filename: str = "upload.csv") -> ImportResult:
    headers, rows = _rows_from_bytes(content, filename)
    mapping = _map_columns(headers)
    required = ("symbol", "date")
    missing = [k for k in required if k not in mapping]
    if missing:
        return ImportResult([], [{"row": 0, "error": f"Missing columns: {', '.join(missing)}. Found: {headers}"}], mapping)
    idx = {k: headers.index(v) for k, v in mapping.items()}
    out: list[ImportedTransaction] = []
    errors: list[dict] = []
    for n, row in enumerate(rows, start=2):
        try:
            get = lambda k: row[idx[k]] if k in idx and idx[k] < len(row) else ""  # noqa: E731
            d = _parse_date(get("date"))
            if d is None:
                raise ValueError(f"Unrecognised date '{get('date')}'")
            qty = _parse_num(get("quantity")) if "quantity" in idx else 0.0
            price = _parse_num(get("price")) if "price" in idx else 0.0
            amount = _parse_num(get("amount")) if "amount" in idx else qty * price
            if qty == 0 and amount and price:
                qty = amount / price
            if price == 0 and amount and qty:
                price = amount / qty
            if amount == 0:
                amount = qty * price
            out.append(
                ImportedTransaction(
                    symbol=get("symbol").strip(),
                    isin=(get("isin").strip() or None) if "isin" in idx else None,
                    txn_type=_parse_type(get("type")) if "type" in idx else ("buy" if amount >= 0 else "sell"),
                    quantity=abs(qty),
                    price=abs(price),
                    amount=abs(amount),
                    fees=_parse_num(get("fees")) if "fees" in idx else 0.0,
                    trade_date=d,
                    row_number=n,
                )
            )
        except Exception as exc:
            errors.append({"row": n, "error": str(exc)})
    return ImportResult(out, errors, mapping)
