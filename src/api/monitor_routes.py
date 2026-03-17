"""
API routes for monitors
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta
import logging

from src.database.database import get_db
from src.database.models import Monitor, MetricReading, OutagePrediction, Outage
from src.monitoring.monitor_service import MonitoringService
from src.utils.resource_categorization import detect_resource_category

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/monitors", tags=["monitors"])


# Resource category constants
RESOURCE_CATEGORIES = [
    "vm",
    "sql_server",
    "app_service",
    "gateway",
    "storage",
    "cache",
    "load_balancer",
    "serverless",
    "cdn",
    "other"
]


@router.get("/categories/list")
async def get_resource_categories():
    """
    Get available resource categories for filtering
    """
    return {
        "categories": RESOURCE_CATEGORIES,
        "descriptions": {
            "vm": "Virtual Machines",
            "sql_server": "SQL Servers & Databases",
            "app_service": "App Services & Web Apps",
            "gateway": "Gateways & API Management",
            "storage": "Storage Accounts & Blob",
            "cache": "Cache Services (Redis, etc)",
            "load_balancer": "Load Balancers",
            "serverless": "Serverless (Functions, Logic Apps)",
            "cdn": "CDN & Front Door",
            "other": "Other Resources"
        }
    }


@router.get("/category/{category}")
async def get_monitors_by_category(
    category: str,
    status: Optional[str] = Query(None, description="Filter by status (up, down, suspended)"),
    db: Session = Depends(get_db)
):
    """
    Get all monitors in a specific category
    """
    if category not in RESOURCE_CATEGORIES:
        raise HTTPException(status_code=400, detail=f"Invalid category. Valid categories: {RESOURCE_CATEGORIES}")
    
    # Query monitors by category
    query = db.query(Monitor).filter(Monitor.resource_category == category)
    
    # Filter by status if provided
    if status:
        query = query.filter(Monitor.status == status)
    
    monitors = query.all()
    monitors_data = []
    
    for monitor in monitors:
        # Get latest metric
        latest_metric = db.query(MetricReading).filter(
            MetricReading.monitor_id == monitor.id
        ).order_by(MetricReading.timestamp.desc()).first()
        
        monitor_data = {
            "id": monitor.id,
            "name": monitor.name or "Unknown",
            "type": monitor.monitor_type or "unknown",
            "status": monitor.status or "unknown",
            "category": monitor.resource_category or "other",
            "url": monitor.url,
            "response_time_ms": latest_metric.response_time_ms if latest_metric else 0,
            "availability_percent": latest_metric.availability_percent if latest_metric else 0,
            "last_checked": latest_metric.timestamp.isoformat() if latest_metric else None
        }
        monitors_data.append(monitor_data)
    
    return {
        "category": category,
        "count": len(monitors_data),
        "monitors": monitors_data
    }


@router.get("/summary/by-category")
async def get_monitors_summary_by_category(db: Session = Depends(get_db)):
    """
    Get summary of monitors grouped by category
    """
    summary = {}
    
    for category in RESOURCE_CATEGORIES:
        monitors = db.query(Monitor).filter(Monitor.resource_category == category).all()
        
        if monitors:
            # Calculate status distribution
            statuses = {"up": 0, "down": 0, "suspended": 0, "unknown": 0}
            for monitor in monitors:
                status = monitor.status or "unknown"
                if status in statuses:
                    statuses[status] += 1
                else:
                    statuses["unknown"] += 1
            
            summary[category] = {
                "total": len(monitors),
                "statuses": statuses,
                "resources": [{"id": m.id, "name": m.name, "status": m.status} for m in monitors]
            }
    
    return {
        "by_category": summary,
        "total_monitors": db.query(Monitor).count()
    }


@router.get("/")
async def list_monitors(
    category: Optional[str] = Query(None, description="Filter by resource category"),
    db: Session = Depends(get_db)
):
    """
    Get all monitors with latest metrics. Can filter by category.
    """
    from sqlalchemy import desc

    # Apply category filter if provided
    if category:
        if category not in RESOURCE_CATEGORIES:
            raise HTTPException(status_code=400, detail=f"Invalid category. Valid: {RESOURCE_CATEGORIES}")
        monitors = db.query(Monitor).filter(Monitor.resource_category == category).all()
    else:
        monitors = db.query(Monitor).all()
    
    monitors_data = []

    for monitor in monitors:
        # Get latest metric reading for this monitor
        latest_metric = db.query(MetricReading).filter(
            MetricReading.monitor_id == monitor.id
        ).order_by(desc(MetricReading.timestamp)).first()

        monitor_data = {
            "id": monitor.id,
            "monitor_id": monitor.monitor_id,
            "name": monitor.name or "Unknown Monitor",
            "url": monitor.url or "N/A",
            "monitor_type": monitor.monitor_type or "unknown",
            "status": monitor.status or "unknown",
            "resource_category": monitor.resource_category or "other",
            "created_at": monitor.created_at.isoformat(),
            "updated_at": monitor.updated_at.isoformat()
        }

        # Add latest metric data with safe defaults
        if latest_metric:
            monitor_data.update({
                "response_time_ms": latest_metric.response_time_ms if latest_metric.response_time_ms is not None else 0,
                "availability_percent": latest_metric.availability_percent if latest_metric.availability_percent is not None else 0,
                "error_count": latest_metric.error_count if latest_metric.error_count is not None else 0,
                "cpu_usage": latest_metric.cpu_usage if latest_metric.cpu_usage is not None else 0,
                "memory_usage": latest_metric.memory_usage if latest_metric.memory_usage is not None else 0,
                "last_checked": latest_metric.timestamp.isoformat()
            })
        else:
            # Default values when no metrics available
            monitor_data.update({
                "response_time_ms": 0,
                "availability_percent": 0,
                "error_count": 0,
                "cpu_usage": 0,
                "memory_usage": 0,
                "last_checked": None
            })

        monitors_data.append(monitor_data)

    return {
        "count": len(monitors_data),
        "monitors": monitors_data
    }


@router.get("/{monitor_id}")
async def get_monitor(monitor_id: int, db: Session = Depends(get_db)):
    """
    Get specific monitor details
    """
    monitor = db.query(Monitor).filter(Monitor.id == monitor_id).first()
    if not monitor:
        raise HTTPException(status_code=404, detail="Monitor not found")
    
    return {
        "id": monitor.id,
        "monitor_id": monitor.monitor_id,
        "name": monitor.name,
        "url": monitor.url,
        "monitor_type": monitor.monitor_type,
        "status": monitor.status,
        "threshold": monitor.threshold,
        "created_at": monitor.created_at.isoformat(),
        "updated_at": monitor.updated_at.isoformat()
    }


@router.get("/{monitor_id}/metrics")
async def get_monitor_metrics(
    monitor_id: int,
    hours: int = Query(24, ge=1, le=720),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db)
):
    """
    Get metrics for a monitor
    """
    monitor = db.query(Monitor).filter(Monitor.id == monitor_id).first()
    if not monitor:
        raise HTTPException(status_code=404, detail="Monitor not found")
    
    start_time = datetime.utcnow() - timedelta(hours=hours)
    
    metrics = db.query(MetricReading).filter(
        MetricReading.monitor_id == monitor_id,
        MetricReading.timestamp >= start_time
    ).order_by(MetricReading.timestamp.desc()).limit(limit).all()
    
    return {
        "monitor_id": monitor_id,
        "monitor_name": monitor.name,
        "period_hours": hours,
        "count": len(metrics),
        "metrics": [
            {
                "id": m.id,
                "timestamp": m.timestamp.isoformat(),
                "response_time_ms": m.response_time_ms,
                "status_code": m.status_code,
                "availability_percent": m.availability_percent,
                "error_count": m.error_count,
                "success_count": m.success_count,
                "cpu_usage": m.cpu_usage,
                "memory_usage": m.memory_usage,
                "disk_usage": m.disk_usage
            }
            for m in metrics
        ]
    }


@router.get("/{monitor_id}/status")
async def get_monitor_status(monitor_id: int, db: Session = Depends(get_db)):
    """
    Get current status of a monitor
    """
    service = MonitoringService(db)
    status = service.get_current_status(monitor_id)
    
    if not status:
        raise HTTPException(status_code=404, detail="Monitor not found")
    
    return status


@router.post("/sync")
async def sync_monitors(db: Session = Depends(get_db)):
    """
    Sync monitors from Site24x7 including their RCA data.
    Updates last_sync timestamp and fetches incident analysis.
    """
    service = MonitoringService(db)
    result = await service.sync_monitors_from_site24x7()
    
    return {
        "message": "Monitors synced successfully with RCA data",
        "synced_count": result.get("synced", 0),
        "rca_fetched_count": result.get("rca_fetched", 0),
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/{monitor_id}/detailed-metrics")
async def get_monitor_detailed_metrics(
    monitor_id: int,
    hours: int = Query(24, ge=1, le=168),
    db: Session = Depends(get_db)
):
    """
    Get detailed metrics for a specific monitor including process info and predictions
    """
    from sqlalchemy import desc
    from datetime import datetime, timedelta
    
    # Get monitor
    monitor = db.query(Monitor).filter(Monitor.id == monitor_id).first()
    if not monitor:
        raise HTTPException(status_code=404, detail="Monitor not found")
    
    # Get recent metrics
    start_time = datetime.utcnow() - timedelta(hours=hours)
    metrics = db.query(MetricReading).filter(
        MetricReading.monitor_id == monitor_id,
        MetricReading.timestamp >= start_time
    ).order_by(desc(MetricReading.timestamp)).all()
    
    # Get recent predictions
    predictions = db.query(OutagePrediction).filter(
        OutagePrediction.monitor_id == monitor_id,
        OutagePrediction.prediction_time >= start_time
    ).order_by(desc(OutagePrediction.prediction_time)).limit(5).all()
    
    # Calculate trends
    if len(metrics) > 1:
        response_times = [m.response_time_ms for m in metrics if m.response_time_ms]
        availabilities = [m.availability_percent for m in metrics if m.availability_percent]
        
        avg_response_time = sum(response_times) / len(response_times) if response_times else 0
        avg_availability = sum(availabilities) / len(availabilities) if availabilities else 0
        
        # Trend analysis
        recent_avg = sum(response_times[:5]) / len(response_times[:5]) if len(response_times) >= 5 else avg_response_time
        trend = "improving" if recent_avg < avg_response_time else "degrading"
    else:
        avg_response_time = 0
        avg_availability = 0
        trend = "unknown"
    
    # Generate AI analysis for this monitor
    ai_analysis = ""
    if hasattr(db, '_session') and hasattr(db._session, 'bind'):
        try:
            from src.reporting.report_service import ReportingService
            reporting_service = ReportingService(db)
            stats = {
                "total_monitors": 1,
                "average_response_time_ms": avg_response_time,
                "average_availability_percent": avg_availability,
                "trend": trend
            }
            pred_data = [
                {
                    "monitor_name": monitor.name,
                    "predicted_outage_time": p.predicted_outage_time.isoformat(),
                    "confidence_score": p.confidence_score,
                    "severity_level": p.severity_level,
                    "contributing_factors": p.contributing_factors
                } for p in predictions
            ]
            ai_analysis = reporting_service.generate_ai_explanation(stats, pred_data)
        except Exception as e:
            ai_analysis = f"AI analysis unavailable: {str(e)}"
    
    return {
        "monitor": {
            "id": monitor.id,
            "name": monitor.name,
            "url": monitor.url,
            "monitor_type": monitor.monitor_type,
            "status": monitor.status,
            "threshold": monitor.threshold,
            "last_checked": metrics[0].timestamp.isoformat() if metrics else None
        },
        "metrics_summary": {
            "total_readings": len(metrics),
            "average_response_time_ms": round(avg_response_time, 2),
            "average_availability_percent": round(avg_availability, 2),
            "trend": trend,
            "time_range_hours": hours
        },
        "recent_metrics": [
            {
                "timestamp": m.timestamp.isoformat(),
                "response_time_ms": m.response_time_ms,
                "availability_percent": m.availability_percent,
                "error_count": m.error_count,
                "cpu_usage": m.cpu_usage,
                "memory_usage": m.memory_usage
            } for m in metrics[:20]  # Last 20 readings
        ],
        "predictions": [
            {
                "prediction_time": p.prediction_time.isoformat(),
                "predicted_outage_time": p.predicted_outage_time.isoformat(),
                "confidence_score": p.confidence_score,
                "probability": p.probability,
                "severity_level": p.severity_level,
                "contributing_factors": p.contributing_factors,
                "model_version": p.model_version
            } for p in predictions
        ],
        "ai_analysis": ai_analysis,
        "recommendations": [
            "Monitor response time trends closely",
            "Check for resource bottlenecks if CPU/memory usage is high",
            "Review error patterns for potential issues",
            "Consider scaling if availability drops below threshold"
        ] if len(metrics) > 0 else []
    }


@router.post("/{monitor_id}/collect-metrics")
async def collect_monitor_metrics(monitor_id: int, db: Session = Depends(get_db)):
    """
    Manually trigger metric collection for a monitor
    """
    service = MonitoringService(db)
    metric = await service.collect_metrics(monitor_id)
    
    if not metric:
        raise HTTPException(status_code=400, detail="Failed to collect metrics")
    
    return {
        "message": "Metrics collected successfully",
        "metric": {
            "id": metric.id,
            "timestamp": metric.timestamp.isoformat(),
            "response_time_ms": metric.response_time_ms,
            "availability_percent": metric.availability_percent
        }
    }


@router.get("/{monitor_id}/analysis")
async def monitor_analysis(monitor_id: int, db: Session = Depends(get_db)):
    """
    Provide AI-powered analysis and reasoning for a specific monitor,
    including a link back to the monitored resource and suggested actions.
    Useful when investigating why a resource is experiencing outages.
    """
    # fetch monitor record
    monitor = db.query(Monitor).filter(Monitor.id == monitor_id).first()
    if not monitor:
        raise HTTPException(status_code=404, detail="Monitor not found")

    # compute basic stats and predictions to feed AI
    from datetime import datetime, timedelta
    from src.reporting.report_service import ReportingService

    start_time = datetime.utcnow() - timedelta(hours=24)
    # simple metrics summary
    metrics = db.query(MetricReading).filter(
        MetricReading.monitor_id == monitor_id,
        MetricReading.timestamp >= start_time
    ).all()
    # get recent predictions (5)
    predictions = db.query(OutagePrediction).filter(
        OutagePrediction.monitor_id == monitor_id,
        OutagePrediction.prediction_time >= start_time
    ).order_by(OutagePrediction.prediction_time.desc()).limit(5).all()

    stats = {
        "total_monitors": 1,
        "average_response_time_ms": (sum(m.response_time_ms or 0 for m in metrics) / len(metrics)) if metrics else 0,
        "average_availability_percent": (sum(m.availability_percent or 0 for m in metrics) / len(metrics)) if metrics else 0,
        "trend": "unknown"
    }
    pred_list = [
        {
            "monitor_name": monitor.name,
            "predicted_outage_time": p.predicted_outage_time.isoformat(),
            "confidence_score": p.confidence_score,
            "severity_level": p.severity_level,
            "contributing_factors": p.contributing_factors
        } for p in predictions
    ]

    reporting_service = ReportingService(db)
    ai_text = reporting_service.generate_ai_explanation(stats, pred_list)

    recommendations = [
        "Review recent error logs for the resource",
        "Compare response time trends against SLA",
        "Check configuration or deployment changes",
        "Investigate network/dns problems if URL is unreachable",
    ]

    return {
        "monitor_id": monitor.id,
        "monitor_name": monitor.name,
        "resource_url": monitor.url,
        "analysis": ai_text,
        "recommendations": recommendations
    }


@router.get("/outage-history")
async def get_outage_history(
    monitor_id: Optional[int] = Query(None),
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db)
):
    """
    Get outage history for a monitor
    """
    from sqlalchemy import desc
    
    query = db.query(Outage)
    
    if monitor_id:
        query = query.filter(Outage.monitor_id == monitor_id)
    
    # Filter by date range
    start_time = datetime.utcnow() - timedelta(days=days)
    query = query.filter(Outage.start_time >= start_time)
    
    outages = query.order_by(desc(Outage.start_time)).limit(100).all()
    
    outages_data = []
    for outage in outages:
        outages_data.append({
            "id": outage.id,
            "monitor_id": outage.monitor_id,
            "start_time": outage.start_time.isoformat() if outage.start_time else None,
            "end_time": outage.end_time.isoformat() if outage.end_time else None,
            "duration_minutes": outage.duration_minutes,
            "status": outage.status,
            "reason": outage.reason,
            "impact_level": outage.impact_level
        })
    
    return {
        "count": len(outages_data),
        "outages": outages_data
    }