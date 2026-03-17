"""
API routes for reporting
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime, timedelta
from fastapi.responses import HTMLResponse, FileResponse
import logging
from io import BytesIO

from src.database.database import get_db
# For performance and optional dependencies we import the service lazily inside handlers

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/")
async def list_reports(
    report_type: Optional[str] = Query(None),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """
    Get recent reports
    """
    from src.reporting.report_service import ReportingService
    service = ReportingService(db)
    reports = service.get_reports(report_type=report_type, limit=limit)
    
    return {
        "count": len(reports),
        "reports": [
            {
                "id": r.id,
                "report_type": r.report_type or "unknown",
                "period_start": r.period_start.isoformat(),
                "period_end": r.period_end.isoformat(),
                "total_monitors": r.total_monitors if r.total_monitors is not None else 0,
                "total_outages": r.total_outages if r.total_outages is not None else 0,
                "total_downtime_minutes": r.total_downtime_minutes if r.total_downtime_minutes is not None else 0,
                "average_response_time": r.average_response_time if r.average_response_time is not None else 0,
                "availability_percent": r.availability_percent if r.availability_percent is not None else 0,
                "prediction_accuracy": r.prediction_accuracy if r.prediction_accuracy is not None else 0,
                "format_type": r.format_type or "html",
                "created_at": r.created_at.isoformat()
            }
            for r in reports
        ]
    }


@router.get("/{report_id}")
async def get_report(report_id: int, db: Session = Depends(get_db)):
    """
    Get specific report
    """
    from src.database.models import Report
    report = db.query(Report).filter(Report.id == report_id).first()
    
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    
    return {
        "id": report.id,
        "report_type": report.report_type or "unknown",
        "period_start": report.period_start.isoformat(),
        "period_end": report.period_end.isoformat(),
        "total_monitors": report.total_monitors if report.total_monitors is not None else 0,
        "total_outages": report.total_outages if report.total_outages is not None else 0,
        "total_downtime_minutes": report.total_downtime_minutes if report.total_downtime_minutes is not None else 0,
        "average_response_time": report.average_response_time if report.average_response_time is not None else 0,
        "availability_percent": report.availability_percent if report.availability_percent is not None else 0,
        "prediction_accuracy": report.prediction_accuracy if report.prediction_accuracy is not None else 0,
        "content_length": len(report.content) if report.content else 0,
        "format_type": report.format_type or "html",
        "created_at": report.created_at.isoformat(),
        "sent_at": report.sent_at.isoformat() if report.sent_at else None
    }


@router.get("/{report_id}/view")
async def view_report(report_id: int, db: Session = Depends(get_db)):
    """
    View report content (HTML)
    """
    from src.database.models import Report
    report = db.query(Report).filter(Report.id == report_id).first()
    
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    
    if report.format_type == "html":
        return HTMLResponse(content=report.content)
    elif report.format_type == "json":
        import json
        return json.loads(report.content)
    else:
        return {"content": report.content}


@router.get("/{report_id}/download")
async def download_report(
    report_id: int,
    format: Optional[str] = Query(None, description="optional format override (html, pdf, or json)"),
    db: Session = Depends(get_db)
):
    """
    Download report as file. Supports multiple formats:
    - html (default): Returns HTML with embedded charts (recommended)
    - pdf: Converts HTML to PDF (may require additional libraries)
    - json: Returns structured JSON data
    
    The HTML format is recommended for best results as it preserves all
    charts, styling, and data exactly as they appear in the view report.
    """
    from src.database.models import Report
    from starlette.responses import StreamingResponse

    report = db.query(Report).filter(Report.id == report_id).first()

    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    # Determine format to use
    use_format = format.lower() if format else "html"
    if use_format not in ["html", "pdf", "json"]:
        use_format = "html"

    # Special case: if user explicitly requested original format and it's not HTML/JSON, use that
    if not format and report.format_type in ["pdf"]:
        use_format = report.format_type

    # Prepare content based on requested format
    if use_format == "html":
        content = report.content or ""
        media_type = "text/html"
        filename = f"report_{report.id}_{report.report_type}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.html"
        
        # Ensure the HTML includes print styles if not already present
        if "@media print" not in content and "<style>" in content:
            # HTML already has complete styling from generation
            pass
        
    elif use_format == "json":
        # Extract data from report and return as JSON
        try:
            import json
            # Try to parse existing content if it's JSON
            try:
                data = json.loads(report.content or "{}")
            except:
                # If stored as HTML, extract key information
                data = {
                    "id": report.id,
                    "report_type": report.report_type,
                    "period_start": report.period_start.isoformat(),
                    "period_end": report.period_end.isoformat(),
                    "total_monitors": report.total_monitors,
                    "total_outages": report.total_outages,
                    "total_downtime_minutes": report.total_downtime_minutes,
                    "average_response_time": report.average_response_time,
                    "availability_percent": report.availability_percent,
                    "prediction_accuracy": report.prediction_accuracy,
                    "created_at": report.created_at.isoformat()
                }
            
            content = json.dumps(data, indent=2)
            media_type = "application/json"
            filename = f"report_{report.id}_{report.report_type}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
        except Exception as e:
            logger.error(f"Error preparing JSON download: {e}")
            raise HTTPException(status_code=500, detail="Failed to prepare JSON report")
            
    elif use_format == "pdf":
        try:
            # Try to convert HTML to PDF
            from src.reporting.report_service import ReportingService
            svc = ReportingService(db)
            
            # If the stored report is already PDF bytes, use that
            if report.format_type == "pdf" and isinstance(report.content, (bytes, bytearray)):
                content = report.content
            else:
                # Convert HTML to PDF
                content = svc.convert_html_to_pdf(report.content or "")
                if not content:
                    # Fallback to HTML if PDF conversion fails
                    logger.warning(f"PDF conversion failed for report {report_id}, falling back to HTML")
                    content = report.content.encode('utf-8')
                    media_type = "text/html"
                    filename = f"report_{report.id}_{report.report_type}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.html"
                else:
                    media_type = "application/pdf"
                    filename = f"report_{report.id}_{report.report_type}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.pdf"
        except Exception as e:
            logger.error(f"Error converting PDF: {e}")
            # Fallback to HTML
            logger.warning(f"PDF conversion failed, falling back to HTML for report {report_id}")
            content = (report.content or "").encode('utf-8')
            media_type = "text/html"
            filename = f"report_{report.id}_{report.report_type}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.html"
    else:
        content = report.content or ""
        media_type = "text/plain"
        filename = f"report_{report.id}.txt"

    # Convert to bytes if needed
    if isinstance(content, str):
        content = content.encode('utf-8')

    # Return with explicit download headers that work across all browsers
    return StreamingResponse(
        iter([content]),  # Wrap content in iterator
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(content)),
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
            "Expires": "0"
        }
    )


@router.post("/generate-daily")
async def generate_daily_report(db: Session = Depends(get_db)):
    """
    Generate daily report manually
    """
    from src.reporting.report_service import ReportingService
    service = ReportingService(db)
    report = service.generate_daily_report()
    
    if not report:
        raise HTTPException(status_code=500, detail="Failed to generate report")
    
    return {
        "message": "Daily report generated successfully",
        "report": {
            "id": report.id,
            "report_type": report.report_type,
            "period_start": report.period_start.isoformat(),
            "period_end": report.period_end.isoformat(),
            "total_monitors": report.total_monitors,
            "total_outages": report.total_outages,
            "availability_percent": report.availability_percent,
            "created_at": report.created_at.isoformat()
        }
    }


@router.get("/statistics/current")
async def get_current_statistics(
    monitor_id: Optional[int] = Query(None),
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db)
):
    """
    Get current monitoring statistics
    """
    from src.reporting.report_service import ReportingService
    service = ReportingService(db)
    start_date = datetime.utcnow() - timedelta(days=days)
    
    statistics = service.calculate_statistics(
        monitor_id=monitor_id,
        start_date=start_date
    )
    
    return {
        "period_days": days,
        "statistics": statistics
    }


@router.get("/accuracy/metrics")
async def get_accuracy_metrics(db: Session = Depends(get_db)):
    """
    Get prediction accuracy metrics
    """
    from src.reporting.report_service import ReportingService
    service = ReportingService(db)
    accuracy = service.calculate_prediction_accuracy()
    
    return {
        "accuracy_metrics": accuracy
    }
