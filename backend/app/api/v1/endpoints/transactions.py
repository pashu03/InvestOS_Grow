from __future__ import annotations

from datetime import date

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.api.deps import DB, CurrentUser, Market, audit
from app.models import Instrument, SIP, Transaction
from app.services import portfolio as P
from app.services.brokers.importers.cas_importer import parse_cas_pdf
from app.services.brokers.importers.csv_importer import ImportedTransaction, parse_transactions_csv
from app.services.sync import dedupe_hash, import_transactions

router = APIRouter(prefix="/transactions", tags=["transactions"])

MAX_UPLOAD = 15 * 1024 * 1024


class TxnIn(BaseModel):
    instrument_id: str
    txn_type: str = Field(pattern="^(buy|sell|sip|dividend|split|bonus|fee|redeem)$")
    quantity: float = Field(ge=0)
    price: float = Field(ge=0)
    fees: float = Field(default=0, ge=0)
    trade_date: date
    notes: str | None = Field(default=None, max_length=300)


class SIPIn(BaseModel):
    instrument_id: str
    amount: float = Field(gt=0)
    day_of_month: int = Field(default=5, ge=1, le=28)
    frequency: str = "monthly"


def _txn(t: Transaction) -> dict:
    return {"id": t.id, "date": t.trade_date.isoformat(), "instrument_id": t.instrument_id, "symbol": t.instrument.symbol, "name": t.instrument.name, "asset_class": t.instrument.asset_class, "type": t.txn_type, "quantity": t.quantity, "price": t.price, "amount": t.amount, "fees": t.fees, "taxes": t.taxes, "source": t.source, "notes": t.notes}


@router.get("")
def list_transactions(user: CurrentUser, db: DB, page: int = 1, page_size: int = Query(50, le=200), txn_type: str | None = None, symbol: str | None = None, start: date | None = None, end: date | None = None):
    is_demo = P.is_demo_for(user)
    q = select(Transaction).where(Transaction.user_id == user.id, Transaction.is_demo == is_demo)
    if txn_type:
        q = q.where(Transaction.txn_type == txn_type)
    if symbol:
        q = q.join(Instrument).where(Instrument.symbol == symbol.upper())
    if start:
        q = q.where(Transaction.trade_date >= start)
    if end:
        q = q.where(Transaction.trade_date <= end)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(q.order_by(Transaction.trade_date.desc(), Transaction.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [_txn(t) for t in rows], "total": total, "page": page, "page_size": page_size}


@router.post("", status_code=201)
def add_transaction(body: TxnIn, user: CurrentUser, request: Request, db: DB, market: Market):
    inst = db.get(Instrument, body.instrument_id)
    if not inst:
        raise HTTPException(status_code=404, detail="Instrument not found")
    is_demo = P.is_demo_for(user)
    amount = round(body.quantity * body.price, 2)
    h = dedupe_hash(user.id, ["manual", inst.id, body.txn_type, f"{body.quantity:.4f}", f"{body.price:.4f}", body.trade_date.isoformat()])
    if db.scalar(select(Transaction.id).where(Transaction.user_id == user.id, Transaction.dedupe_hash == h)):
        raise HTTPException(status_code=409, detail="An identical transaction already exists.")
    t = Transaction(user_id=user.id, instrument_id=inst.id, txn_type=body.txn_type, quantity=body.quantity, price=body.price, amount=amount, fees=body.fees, trade_date=body.trade_date, source="manual", dedupe_hash=h, is_demo=is_demo, notes=body.notes)
    db.add(t)
    db.flush()
    P.rebuild_holdings_from_transactions(db, user.id, is_demo, source="manual")
    P.refresh_holding_prices(db, user, market)
    P.rebuild_snapshots(db, user)
    audit(db, request, user.id, "transaction.added", "transaction", t.id)
    db.commit()
    return _txn(t)


@router.delete("/{txn_id}", status_code=204)
def delete_transaction(txn_id: str, user: CurrentUser, request: Request, db: DB):
    t = db.get(Transaction, txn_id)
    if not t or t.user_id != user.id:
        raise HTTPException(status_code=404, detail="Not found")
    if t.source == "broker":
        raise HTTPException(status_code=400, detail="Broker-synced transactions cannot be deleted.")
    is_demo = t.is_demo
    db.delete(t)
    db.flush()
    P.rebuild_holdings_from_transactions(db, user.id, is_demo)
    P.rebuild_snapshots(db, user)
    audit(db, request, user.id, "transaction.deleted", "transaction", txn_id)
    db.commit()


@router.post("/import/csv")
async def import_csv(user: CurrentUser, request: Request, db: DB, file: UploadFile = File(...), instrument_type: str = Form("EQ"), dry_run: bool = Form(False)):
    content = await file.read()
    if len(content) > MAX_UPLOAD:
        raise HTTPException(status_code=413, detail="File too large (max 15 MB)")
    result = parse_transactions_csv(content, file.filename or "upload.csv")
    preview = [{"row": r.row_number, "symbol": r.symbol, "type": r.txn_type, "quantity": r.quantity, "price": r.price, "amount": r.amount, "date": r.trade_date.isoformat()} for r in result.transactions[:20]]
    if dry_run or not result.transactions:
        return {"parsed": len(result.transactions), "errors": result.errors, "detected_columns": result.detected_columns, "preview": preview, "imported": 0}
    stats = import_transactions(db, user, result.transactions, source=f"csv:{(file.filename or 'upload')[:30]}", is_demo=P.is_demo_for(user), instrument_type=instrument_type)
    audit(db, request, user.id, "transaction.import_csv", meta={"file": file.filename, **{k: v for k, v in stats.items() if k != 'new_instruments'}})
    db.commit()
    return {"parsed": len(result.transactions), "errors": result.errors, "detected_columns": result.detected_columns, "preview": preview, **stats}


@router.post("/import/cas")
async def import_cas(user: CurrentUser, request: Request, db: DB, file: UploadFile = File(...), password: str | None = Form(None), dry_run: bool = Form(False)):
    content = await file.read()
    if len(content) > MAX_UPLOAD:
        raise HTTPException(status_code=413, detail="File too large (max 15 MB)")
    result = parse_cas_pdf(content, password)
    if result.errors and not result.transactions:
        raise HTTPException(status_code=422, detail=result.errors[0])
    rows = [
        ImportedTransaction(symbol=t.scheme_name, isin=t.isin, txn_type=t.txn_type, quantity=abs(t.units), price=t.nav, amount=abs(t.amount), fees=0.0, trade_date=t.trade_date, row_number=i)
        for i, t in enumerate(result.transactions)
        if t.txn_type in ("buy", "sip", "sell") and t.units
    ]
    preview = [{"scheme": r.symbol, "type": r.txn_type, "units": r.quantity, "nav": r.price, "amount": r.amount, "date": r.trade_date.isoformat()} for r in rows[:20]]
    if dry_run:
        return {"parsed": len(rows), "schemes": result.schemes, "errors": result.errors, "preview": preview, "imported": 0}
    stats = import_transactions(db, user, rows, source="cas", is_demo=P.is_demo_for(user), instrument_type="MF", exchange="MF")
    audit(db, request, user.id, "transaction.import_cas", meta={k: v for k, v in stats.items() if k != 'new_instruments'})
    db.commit()
    return {"parsed": len(rows), "schemes": result.schemes, "errors": result.errors, "preview": preview, **stats}


# ---- SIPs ---------------------------------------------------------------
@router.post("/sips", status_code=201)
def create_sip(body: SIPIn, user: CurrentUser, request: Request, db: DB):
    inst = db.get(Instrument, body.instrument_id)
    if not inst:
        raise HTTPException(status_code=404, detail="Instrument not found")
    today = date.today()
    nxt = date(today.year, today.month, body.day_of_month)
    if nxt <= today:
        nxt = date(today.year + (1 if today.month == 12 else 0), 1 if today.month == 12 else today.month + 1, body.day_of_month)
    s = SIP(user_id=user.id, instrument_id=inst.id, amount=body.amount, frequency=body.frequency, day_of_month=body.day_of_month, next_date=nxt, is_demo=P.is_demo_for(user))
    db.add(s)
    audit(db, request, user.id, "sip.created", "sip", s.id)
    db.commit()
    return {"id": s.id, "next_date": s.next_date.isoformat()}


@router.patch("/sips/{sip_id}")
def update_sip(sip_id: str, user: CurrentUser, request: Request, db: DB, status: str | None = None, amount: float | None = None):
    s = db.get(SIP, sip_id)
    if not s or s.user_id != user.id:
        raise HTTPException(status_code=404, detail="Not found")
    if status in ("active", "paused", "stopped"):
        s.status = status
    if amount and amount > 0:
        s.amount = amount
    audit(db, request, user.id, "sip.updated", "sip", s.id)
    db.commit()
    return {"id": s.id, "status": s.status, "amount": s.amount}
