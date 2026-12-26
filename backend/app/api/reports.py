from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.api.deps import get_current_user
from app.api.recommendations import get_recommendation
from app.core.config import settings
from app.database.session import get_db
from app.models.material import ScientificReference
from app.models.recommendation import GeneratedReport
from app.models.user import User
from app.reports.pdf_generator import generate_recommendation_pdf

router = APIRouter(prefix="/api/reports", tags=["Reports"])


@router.get("/{session_id}/download")
def download_report(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session_detail = get_recommendation(session_id, current_user, db)
    refs = [
        {
            "authors": r.authors,
            "publication_year": r.publication_year,
            "title": r.title,
            "publisher_or_journal": r.publisher_or_journal,
        }
        for r in db.query(ScientificReference).order_by(ScientificReference.publication_year.desc()).all()
    ]

    safe_food = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in session_detail.food_name)[:40]
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    file_name = f"PackSense_Report_{session_id}_{safe_food}_{timestamp}.pdf"
    output_path = settings.reports_path / file_name

    generate_recommendation_pdf(output_path, session_detail.model_dump(), references=refs)

    if not output_path.exists():
        raise HTTPException(status_code=500, detail="Failed to generate PDF report.")

    report_rec = GeneratedReport(
        session_id=session_id,
        user_id=current_user.id,
        file_name=file_name,
        file_path=str(output_path),
        file_size_bytes=output_path.stat().st_size,
    )
    db.add(report_rec)
    db.commit()

    return FileResponse(
        path=str(output_path),
        media_type="application/pdf",
        filename=file_name,
    )
