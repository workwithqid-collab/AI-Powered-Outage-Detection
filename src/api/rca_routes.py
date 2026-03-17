"""
API routes for Root Cause Analysis (RCA)
Follows SOLID principles: Single Responsibility for RCA-related endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
import logging

from src.database.database import get_db
from src.database.models import Monitor, RootCauseAnalysis
from src.rca.rca_service import RCAService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/rca", tags=["RCA - Root Cause Analysis"])


@router.get("/monitor/{monitor_id}/latest")
async def get_latest_rca(monitor_id: int, db: Session = Depends(get_db)):
    """
    Get the latest RCA record for a specific monitor.
    Returns comprehensive RCA data including root cause, contributing factors, resolution steps.
    """
    try:
        monitor = db.query(Monitor).filter(Monitor.id == monitor_id).first()
        if not monitor:
            raise HTTPException(status_code=404, detail="Monitor not found")

        rca_service = RCAService(db)
        latest_rca = await rca_service.get_latest_rca(monitor_id)

        if not latest_rca:
            return {
                "monitor_id": monitor_id,
                "monitor_name": monitor.name,
                "rca": None,
                "message": "No RCA data available yet"
            }

        rca_summary = rca_service.get_rca_summary(latest_rca)

        return {
            "monitor_id": monitor_id,
            "monitor_name": monitor.name,
            "last_sync": monitor.last_sync.isoformat() if monitor.last_sync else None,
            "rca": rca_summary
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching latest RCA: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error fetching RCA: {str(e)}")


@router.get("/monitor/{monitor_id}/history")
async def get_rca_history(
    monitor_id: int,
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """
    Get RCA history for a monitor (last N incidents).
    Useful for identifying patterns and recurring issues.
    """
    try:
        monitor = db.query(Monitor).filter(Monitor.id == monitor_id).first()
        if not monitor:
            raise HTTPException(status_code=404, detail="Monitor not found")

        rca_service = RCAService(db)
        rca_records = await rca_service.get_rca_for_monitor(monitor_id, limit)

        summaries = [rca_service.get_rca_summary(rca) for rca in rca_records]

        return {
            "monitor_id": monitor_id,
            "monitor_name": monitor.name,
            "count": len(summaries),
            "rcas": summaries
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching RCA history: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error fetching RCA history: {str(e)}")


@router.get("/{rca_id}")
async def get_rca_details(rca_id: int, db: Session = Depends(get_db)):
    """
    Get complete details for a specific RCA record.
    Includes all analysis, metrics, resolution steps, and preventive actions.
    """
    try:
        rca = db.query(RootCauseAnalysis).filter(RootCauseAnalysis.id == rca_id).first()
        if not rca:
            raise HTTPException(status_code=404, detail="RCA record not found")

        monitor = db.query(Monitor).filter(Monitor.id == rca.monitor_id).first()
        rca_service = RCAService(db)
        rca_summary = rca_service.get_rca_summary(rca)

        return {
            "rca_id": rca_id,
            "monitor_id": rca.monitor_id,
            "monitor_name": monitor.name if monitor else "Unknown",
            "rca": rca_summary
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching RCA details: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error fetching RCA details: {str(e)}")


@router.get("/monitor/{monitor_id}/recurring-issues")
async def get_recurring_issues(
    monitor_id: int,
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db)
):
    """
    Identify recurring issues for a monitor.
    Analyzes RCA data over time period to find patterns.
    """
    try:
        from datetime import timedelta
        from sqlalchemy import func

        monitor = db.query(Monitor).filter(Monitor.id == monitor_id).first()
        if not monitor:
            raise HTTPException(status_code=404, detail="Monitor not found")

        start_date = datetime.utcnow() - timedelta(days=days)

        # Find recurring root cause categories
        rca_records = db.query(RootCauseAnalysis).filter(
            RootCauseAnalysis.monitor_id == monitor_id,
            RootCauseAnalysis.start_time >= start_date
        ).all()

        # Group by root cause category
        cause_frequency = {}
        for rca in rca_records:
            cause = rca.root_cause_category or "unknown"
            if cause not in cause_frequency:
                cause_frequency[cause] = {"count": 0, "total_duration": 0, "incidents": []}
            cause_frequency[cause]["count"] += 1
            if rca.duration_minutes:
                cause_frequency[cause]["total_duration"] += rca.duration_minutes
            cause_frequency[cause]["incidents"].append({
                "id": rca.id,
                "start_time": rca.start_time.isoformat() if rca.start_time else None,
                "duration_minutes": rca.duration_minutes
            })

        # Sort by frequency
        sorted_causes = sorted(cause_frequency.items(), key=lambda x: x[1]["count"], reverse=True)

        return {
            "monitor_id": monitor_id,
            "monitor_name": monitor.name,
            "period_days": days,
            "total_incidents": len(rca_records),
            "recurring_patterns": [
                {
                    "root_cause": cause,
                    "frequency": data["count"],
                    "avg_duration_minutes": round(data["total_duration"] / data["count"], 2) if data["count"] > 0 else 0,
                    "recent_incidents": sorted(data["incidents"], key=lambda x: x["start_time"], reverse=True)[:3]
                }
                for cause, data in sorted_causes
            ]
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching recurring issues: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error fetching recurring issues: {str(e)}")


@router.get("/summary/critical")
async def get_critical_rca_summary(
    hours: int = Query(24, ge=1, le=720),
    db: Session = Depends(get_db)
):
    """
    Get summary of critical RCA issues in the last N hours.
    Shows most impactful incidents and their root causes.
    """
    try:
        from datetime import timedelta

        start_time = datetime.utcnow() - timedelta(hours=hours)

        critical_rcas = db.query(RootCauseAnalysis).filter(
            RootCauseAnalysis.severity.in_(["critical", "high"]),
            RootCauseAnalysis.start_time >= start_time
        ).order_by(RootCauseAnalysis.start_time.desc()).limit(20).all()

        rca_service = RCAService(db)
        summaries = [rca_service.get_rca_summary(rca) for rca in critical_rcas]

        # Calculate statistics
        total_incidents = len(summaries)
        total_downtime = sum(rca.get("duration_minutes", 0) or 0 for rca in summaries)
        total_affected_users = sum(rca.get("affected_users_count", 0) or 0 for rca in summaries)

        # Group by category
        categories = {}
        for rca in summaries:
            cat = rca.get("root_cause_category", "unknown")
            if cat not in categories:
                categories[cat] = {"count": 0, "rcas": []}
            categories[cat]["count"] += 1
            categories[cat]["rcas"].append(rca)

        return {
            "period_hours": hours,
            "total_critical_incidents": total_incidents,
            "total_downtime_minutes": round(total_downtime, 2),
            "total_affected_users": total_affected_users,
            "avg_downtime_per_incident": round(total_downtime / total_incidents, 2) if total_incidents > 0 else 0,
            "incidents_by_root_cause": {
                cause: {
                    "count": data["count"],
                    "incidents": data["rcas"][:5]  # Limit to 5 per category
                }
                for cause, data in categories.items()
            }
        }

    except Exception as e:
        logger.error(f"Error fetching critical RCA summary: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error fetching RCA summary: {str(e)}")
