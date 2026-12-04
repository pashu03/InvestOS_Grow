"""Report generation: CSV, Excel and PDF exports."""
from __future__ import annotations

import csv
import io
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Transaction, User
from app.services import portfolio as P
from app.services.market.service import MarketDataService

REPORT_TYPES = ["performance", "holdings", "allocation", "risk", "transactions", "dividends", "capital_gains", "benchmark"]


def build_report_data(db: Session, user: User, market: MarketDataService, report_type: str, start: date | None, end: date | None, rng: str = "1Y") -> dict:
    holdings = [h for h in P.refresh_holding_prices(db, user, market) if h.quantity > 0]
    end = end or date.today()
    if report_type == "holdings":
        rows = P.holding_rows(holdings)
        return {"title": "Holdings", "columns": ["symbol", "name", "asset_class", "sector", "quantity", "average_price", "current_price", "invested", "current_value", "pnl", "pnl_pct", "weight_pct"], "rows": rows}
    if report_type == "performance":
        perf = P.performance_series(db, user, rng, start, end)
        rows = [{"date": s["date"], "value": s["value"], "invested": s["invested"], "nifty": s["nifty"], "sensex": s["sensex"]} for s in perf["series"]]
        return {"title": f"Performance ({perf['start']} to {perf['end']})", "columns": ["date", "value", "invested", "nifty", "sensex"], "rows": rows, "summary": perf["comparison"]}
    if report_type == "allocation":
        a = P.allocation_report(holdings)
        rows = [{"dimension": "asset_class", **r} for r in a["by_asset_class"]] + [{"dimension": "sector", **r} for r in a["by_sector"]] + [{"dimension": "market_cap", **r} for r in a["by_market_cap"]]
        return {"title": "Asset allocation", "columns": ["dimension", "label", "value", "pct"], "rows": rows}
    if report_type == "risk":
        perf = P.performance_series(db, user, rng, start, end)
        health = P.health_report(db, user, holdings, perf)
        rows = [{"metric": k, "value": v} for k, v in (perf["risk"] or {}).items()] + [{"metric": f"health:{f['label']}", "value": f["score"]} for f in health["factors"]]
        return {"title": "Risk analysis", "columns": ["metric", "value"], "rows": rows}
    if report_type == "transactions":
        q = select(Transaction).where(Transaction.user_id == user.id, Transaction.is_demo == P.is_demo_for(user))
        if start:
            q = q.where(Transaction.trade_date >= start)
        q = q.where(Transaction.trade_date <= end).order_by(Transaction.trade_date.desc())
        rows = [{"date": t.trade_date.isoformat(), "symbol": t.instrument.symbol, "name": t.instrument.name, "type": t.txn_type, "quantity": t.quantity, "price": t.price, "amount": t.amount, "fees": t.fees, "source": t.source} for t in db.scalars(q).all()]
        return {"title": "Transactions", "columns": ["date", "symbol", "name", "type", "quantity", "price", "amount", "fees", "source"], "rows": rows}
    if report_type == "dividends":
        d = P.dividend_report(db, user)
        return {"title": "Dividend income", "columns": ["month", "amount"], "rows": d["by_month"], "summary": {"total": d["total"], "this_fy": d["this_fy"]}}
    if report_type == "capital_gains":
        t = P.tax_report(db, user, holdings)
        r = t["realised"]
        rows = [{"item": k, "value": v} for k, v in r.items() if k != "assumptions"]
        return {"title": "Estimated capital gains", "columns": ["item", "value"], "rows": rows, "summary": r["assumptions"]}
    if report_type == "benchmark":
        perf = P.performance_series(db, user, rng, start, end)
        rows = [{"series": "portfolio", **perf["comparison"]["portfolio"]}] + [{"series": k, **v} for k, v in perf["comparison"]["benchmarks"].items()] if perf["comparison"] else []
        return {"title": "Benchmark comparison", "columns": ["series", "return_pct", "annualised_pct", "alpha_pct"], "rows": rows}
    raise ValueError(f"Unknown report type {report_type}")


def to_csv(data: dict) -> bytes:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=data["columns"], extrasaction="ignore")
    w.writeheader()
    for r in data["rows"]:
        w.writerow(r)
    return buf.getvalue().encode("utf-8-sig")


def to_xlsx(data: dict) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = data["title"][:30]
    ws.append(data["columns"])
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F2937")
    for r in data["rows"]:
        ws.append([r.get(c) for c in data["columns"]])
    for i, col in enumerate(data["columns"], start=1):
        ws.column_dimensions[get_column_letter(i)].width = max(12, min(40, len(col) + 6))
    ws.freeze_panes = "A2"
    if data.get("summary"):
        ws2 = wb.create_sheet("Summary")
        for k, v in (data["summary"] or {}).items():
            ws2.append([k, str(v)])
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def to_pdf(data: dict, user_label: str) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=24, rightMargin=24, topMargin=24, bottomMargin=24)
    styles = getSampleStyleSheet()
    story = [Paragraph(f"InvestOS - {data['title']}", styles["Title"]), Paragraph(f"Generated {datetime.now():%d %b %Y %H:%M} for {user_label}", styles["Normal"]), Spacer(1, 10)]
    cols = data["columns"]
    rows = [[str(r.get(c, "") if r.get(c) is not None else "") for c in cols] for r in data["rows"][:400]]
    table = Table([cols] + rows, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F2937")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#D1D5DB")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F4F6")]),
            ]
        )
    )
    story.append(table)
    if data.get("summary"):
        story.append(Spacer(1, 12))
        story.append(Paragraph("Summary: " + ", ".join(f"{k}: {v}" for k, v in data["summary"].items()), styles["Normal"]))
    story.append(Spacer(1, 12))
    story.append(Paragraph("Figures are computed by InvestOS from your ledger and market data; tax figures are estimates, not advice.", styles["Italic"]))
    doc.build(story)
    return buf.getvalue()
