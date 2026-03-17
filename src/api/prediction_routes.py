"""
API routes for predictions
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime, timedelta
import logging

from src.database.database import get_db
from src.database.models import OutagePrediction, Monitor
from src.prediction.prediction_service import OutagePredictionService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/predictions", tags=["predictions"])


@router.get("/")
async def list_predictions(
    monitor_id: Optional[int] = Query(None),
    # default to last 48 hours so recent predictions arent hidden by default
    hours: int = Query(48, ge=1, le=720),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """
    Get recent predictions
    """
    service = OutagePredictionService(db)
    predictions = service.get_predictions(
        monitor_id=monitor_id,
        hours=hours,
        limit=limit
    )
    
    return {
        "count": len(predictions),
        "predictions": [
            {
                "id": p.id,
                "monitor_id": p.monitor_id,
                "monitor_name": p.monitor.name if p.monitor else "Unknown",
                "prediction_time": p.prediction_time.isoformat(),
                "predicted_outage_time": p.predicted_outage_time.isoformat(),
                "confidence_score": p.confidence_score if p.confidence_score is not None else 0,
                "probability": p.probability if p.probability is not None else 0,
                "severity_level": p.severity_level or "unknown",
                "contributing_factors": p.contributing_factors or "No data",
                "model_version": p.model_version or "1.0"
            }
            for p in predictions
        ]
    }


@router.get("/critical-resources")
async def get_critical_resources(
    top_n: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db)
):
    """
    Get prediction of which resources are most likely to become critical
    """
    service = OutagePredictionService(db)
    critical_resources = service.predict_critical_resources(top_n=top_n)
    
    # Enrich with current monitor status
    for resource in critical_resources:
        monitor = db.query(Monitor).filter(Monitor.id == resource['monitor_id']).first()
        if monitor:
            resource['status'] = monitor.status or 'unknown'
        else:
            resource['status'] = 'unknown'
    
    return {
        "count": len(critical_resources),
        "critical_resources": critical_resources,
        "analysis_timestamp": datetime.utcnow().isoformat(),
        "risk_levels": {
            "critical": "Immediate attention required - high risk of outage",
            "high": "Monitor closely - potential issues developing",
            "medium": "Keep an eye on - early warning signs present"
        }
    }


@router.get("/{prediction_id}")
async def get_prediction(prediction_id: int, db: Session = Depends(get_db)):
    """
    Get specific prediction
    """
    prediction = db.query(OutagePrediction).filter(
        OutagePrediction.id == prediction_id
    ).first()
    
    if not prediction:
        raise HTTPException(status_code=404, detail="Prediction not found")
    
    return {
        "id": prediction.id,
        "monitor_id": prediction.monitor_id,
        "monitor_name": prediction.monitor.name if prediction.monitor else "Unknown",
        "prediction_time": prediction.prediction_time.isoformat(),
        "predicted_outage_time": prediction.predicted_outage_time.isoformat(),
        "confidence_score": prediction.confidence_score if prediction.confidence_score is not None else 0,
        "probability": prediction.probability if prediction.probability is not None else 0,
        "severity_level": prediction.severity_level or "unknown",
        "contributing_factors": prediction.contributing_factors or "No data",
        "model_version": prediction.model_version or "1.0",
        "is_accurate": prediction.is_accurate
    }


@router.post("/predict/{monitor_id}")
async def predict_monitor_outage(
    monitor_id: int,
    hours_ahead: int = Query(24, ge=1, le=168),
    db: Session = Depends(get_db)
):
    """
    Manually trigger prediction for a monitor
    """
    service = OutagePredictionService(db)
    prediction = await service.predict_outage(monitor_id, hours_ahead)
    
    if not prediction:
        return {
            "message": "No significant risk detected",
            "monitor_id": monitor_id,
            "prediction": None
        }
    
    return {
        "message": "Prediction created successfully",
        "prediction": {
            "id": prediction.id,
            "monitor_id": prediction.monitor_id,
            "predicted_outage_time": prediction.predicted_outage_time.isoformat(),
            "confidence_score": prediction.confidence_score,
            "severity_level": prediction.severity_level,
            "contributing_factors": prediction.contributing_factors
        }
    }


@router.post("/predict-all")
async def predict_all_monitors(db: Session = Depends(get_db)):
    """
    Run predictions for all monitors
    """
    service = OutagePredictionService(db)
    count = await service.predict_all_monitors()
    
    return {
        "message": "Predictions completed",
        "predictions_created": count
    }


@router.get("/accuracy/overall")
async def get_prediction_accuracy(db: Session = Depends(get_db)):
    """
    Get overall prediction accuracy metrics
    """
    service = OutagePredictionService(db)
    accuracy = service.evaluate_prediction_accuracy()
    
    return {
        "accuracy_percent": accuracy * 100,
        "accuracy_decimal": accuracy
    }
