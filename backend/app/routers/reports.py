from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import Analysis, User
from app.services.reports import report_html, report_json, report_markdown, report_pdf

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _owned(db: Session, user: User, analysis_id: str) -> Analysis:
    analysis = db.query(Analysis).filter(Analysis.id == analysis_id, Analysis.org_id == user.org_id).first()
    if analysis is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    if analysis.status != "complete":
        raise HTTPException(status_code=400, detail="Analysis is not complete")
    return analysis


@router.get("/{analysis_id}.json")
def export_json(analysis_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return report_json(_owned(db, user, analysis_id))


@router.get("/{analysis_id}.md")
def export_md(analysis_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return PlainTextResponse(report_markdown(_owned(db, user, analysis_id)), media_type="text/markdown")


@router.get("/{analysis_id}.html", response_class=HTMLResponse)
def export_html(analysis_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return HTMLResponse(report_html(_owned(db, user, analysis_id)))


@router.get("/{analysis_id}.pdf")
def export_pdf(analysis_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    data = report_pdf(_owned(db, user, analysis_id))
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="gapscout-{analysis_id}.pdf"'},
    )
