from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import Response

from app.api.deps import DB, CurrentUser, Market, audit
from app.services.reports import REPORT_TYPES, build_report_data, to_csv, to_pdf, to_xlsx

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/types")
def types():
    return {"types": REPORT_TYPES, "formats": ["json", "csv", "xlsx", "pdf"]}


@router.get("/{report_type}")
def report(report_type: str, user: CurrentUser, request: Request, db: DB, market: Market, format: str = Query("json", pattern="^(json|csv|xlsx|pdf)$"), range: str = "1Y", start: date | None = None, end: date | None = None):
    if report_type not in REPORT_TYPES:
        raise HTTPException(status_code=404, detail="Unknown report type")
    data = build_report_data(db, user, market, report_type, start, end, range)
    audit(db, request, user.id, "report.generated", "report", report_type, {"format": format})
    db.commit()
    fname = f"investos-{report_type}-{date.today().isoformat()}"
    if format == "csv":
        return Response(to_csv(data), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{fname}.csv"'})
    if format == "xlsx":
        return Response(to_xlsx(data), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="{fname}.xlsx"'})
    if format == "pdf":
        return Response(to_pdf(data, user.full_name or user.email), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{fname}.pdf"'})
    return data
