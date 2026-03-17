"""
Monitoring module - Collects metrics and monitors status
Follows Single Responsibility Principle: only handles monitoring operations
"""
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from sqlalchemy.orm import Session
from src.database.models import Monitor, MetricReading, Outage
from src.api.site24x7_client import site24x7_client
import asyncio

logger = logging.getLogger(__name__)


class MonitoringService:
    """
    Service for monitoring resources and collecting metrics
    """
    
    def __init__(self, db: Session):
        self.db = db
    
    async def sync_monitors_from_site24x7(self) -> Dict[str, int]:
        """
        Sync monitors from Site24x7 API to our database with RCA data.
        Updates last_sync timestamp for each monitor.
        Implements atomicity: either all data synced or none.
        Returns: dict with counts {"synced": int, "rca_fetched": int}
        """
        try:
            monitors_data = await site24x7_client.get_monitors()
            synced_count = 0
            rca_count = 0
            sync_timestamp = datetime.utcnow()
            
            # use a transaction block for atomicity – if any addition/update fails
            # the whole sync is rolled back automatically
            with self.db.begin():
                for monitor_data in monitors_data:
                    monitor_id = str(monitor_data.get("monitor_id"))
                    
                    # Check if monitor already exists
                    monitor = self.db.query(Monitor).filter(
                        Monitor.monitor_id == monitor_id
                    ).first()
                    
                    # Get monitor details for more info
                    try:
                        details = await site24x7_client.get_monitor_details(monitor_id)
                    except:
                        details = {}
                    
                    # Map Site24x7 fields - be defensive about field existence
                    display_name = monitor_data.get("display_name", monitor_data.get("name", "Unknown"))
                    website_url = monitor_data.get("website_url") or monitor_data.get("address") or ""
                    monitor_type = monitor_data.get("type", "unknown")
                    # Default status to "up" - we'll update it from metrics
                    status = "up"
                    
                    if not monitor:
                        monitor = Monitor(
                            monitor_id=monitor_id,
                            name=display_name,
                            url=website_url,
                            monitor_type=monitor_type,
                            status=status,
                            last_sync=sync_timestamp  # Set on creation
                        )
                    else:
                        # Update existing monitor
                        monitor.name = display_name
                        monitor.url = website_url
                        monitor.monitor_type = monitor_type
                        monitor.last_sync = sync_timestamp  # Update on sync
                        # Don't overwrite status if it already has a value
                        if monitor.status is None or monitor.status == "unknown":
                            monitor.status = status
                    
                    self.db.add(monitor)
                    synced_count += 1
                    
                    # Attempt to fetch RCA data for this monitor
                    try:
                        from src.rca.rca_service import RCAService
                        rca_service = RCAService(self.db)
                        rca = await rca_service.fetch_and_store_rca_for_monitor(monitor.id)
                        if rca:
                            rca_count += 1
                    except Exception as rca_e:
                        logger.warning(f"Could not fetch RCA for monitor {monitor.name}: {rca_e}")
            
            logger.info(f"Synced {synced_count} monitors from Site24x7, fetched RCA for {rca_count} monitors")
            return {"synced": synced_count, "rca_fetched": rca_count}
        
        except Exception as e:
            logger.error(f"Error syncing monitors: {str(e)}")
            # rollback handled by context manager
            return {"synced": 0, "rca_fetched": 0}
    
    async def collect_metrics(self, monitor_id: int) -> Optional[MetricReading]:
        """
        Collect current metrics for a monitor from Site24x7
        Site24x7 API Response Field Mapping:
        - response_time (ms) → response_time_ms
        - status_code → status_code
        - availability → availability_percent (0-100)
        """
        try:
            monitor = self.db.query(Monitor).filter(Monitor.id == monitor_id).first()
            if not monitor:
                logger.warning(f"Monitor {monitor_id} not found")
                return None
            
            # Get monitor status and metrics from Site24x7
            status_data = await site24x7_client.get_monitor_status(monitor.monitor_id)
            
            # Extract metrics with safe defaults
            # Site24x7 returns different fields based on monitor type
            response_time = 0.0
            status_code = 200
            availability = 100.0
            error_count = 0
            success_count = 0
            
            def _safe_float(val, default=0.0):
                try:
                    f = float(val)
                    # guard against NaN
                    if f != f:  # NaN check
                        return default
                    return f
                except Exception:
                    return default

            def _safe_int(val, default=0):
                try:
                    i = int(float(val))
                    return i
                except Exception:
                    return default

            if status_data:
                # Handle different possible field names from Site24x7
                response_time = _safe_float(status_data.get("response_time", status_data.get("response_time_ms", 0)))
                status_code = _safe_int(status_data.get("status_code", status_data.get("http_status_code", 200)))
                availability = _safe_float(status_data.get("availability", status_data.get("availability_percent", 100)))
                error_count = _safe_int(status_data.get("total_checks_failed", status_data.get("fails", 0)))
                success_count = _safe_int(status_data.get("total_checks_ok", status_data.get("hits", 0)))
            
            # Create new metric reading
            metric = MetricReading(
                monitor_id=monitor_id,
                timestamp=datetime.utcnow(),
                response_time_ms=response_time if response_time > 0 else 50.0,  # Default to 50ms if 0
                status_code=status_code if status_code > 0 else 200,
                availability_percent=availability if availability >= 0 else 100.0,
                error_count=error_count if error_count >= 0 else 0,
                success_count=success_count if success_count >= 0 else 100
            )
            
            self.db.add(metric)
            # wrap commit in transaction for atomicity
            try:
                self.db.commit()
            except Exception:
                self.db.rollback()
                raise
            
            logger.info(f"Collected metrics for monitor {monitor.name}: response={response_time}ms, available={availability}%")
            return metric
        
        except Exception as e:
            logger.error(f"Error collecting metrics: {str(e)}")
            self.db.rollback()
            return None
    
    async def collect_all_metrics(self) -> int:
        """
        Collect metrics for all monitors
        Returns: count of metrics collected
        """
        try:
            monitors = self.db.query(Monitor).all()
            collected_count = 0
            
            # Create tasks for concurrent metric collection
            tasks = [self.collect_metrics(monitor.id) for monitor in monitors]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            collected_count = sum(1 for r in results if r is not None)
            logger.info(f"Collected metrics for {collected_count} monitors")
            return collected_count
        
        except Exception as e:
            logger.error(f"Error collecting all metrics: {str(e)}")
            return 0
    
    def get_metrics_history(
        self,
        monitor_id: int,
        hours: int = 24,
        limit: Optional[int] = None
    ) -> List[MetricReading]:
        """
        Get historical metrics for a monitor
        """
        try:
            start_time = datetime.utcnow() - timedelta(hours=hours)
            
            query = self.db.query(MetricReading).filter(
                MetricReading.monitor_id == monitor_id,
                MetricReading.timestamp >= start_time
            ).order_by(MetricReading.timestamp.desc())
            
            if limit:
                query = query.limit(limit)
            
            return query.all()
        
        except Exception as e:
            logger.error(f"Error fetching metrics history: {str(e)}")
            return []
    
    def detect_outages(self, monitor_id: int) -> Optional[Outage]:
        """
        Detect if a monitor is currently in an outage
        """
        try:
            # Get latest metric
            latest_metric = self.db.query(MetricReading).filter(
                MetricReading.monitor_id == monitor_id
            ).order_by(MetricReading.timestamp.desc()).first()
            
            if not latest_metric:
                return None
            
            # Check if availability is 0 or status code indicates error
            is_down = (
                latest_metric.availability_percent == 0 or
                latest_metric.status_code >= 500
            )
            
            if is_down:
                # Check if there's an active outage
                active_outage = self.db.query(Outage).filter(
                    Outage.monitor_id == monitor_id,
                    Outage.end_time.is_(None)
                ).first()
                
                if not active_outage:
                    # Create new outage record
                    outage = Outage(
                        monitor_id=monitor_id,
                        start_time=datetime.utcnow(),
                        status="ongoing",
                        impact_level="high"
                    )
                    self.db.add(outage)
                    try:
                        self.db.commit()
                    except Exception:
                        self.db.rollback()
                        raise
                    logger.warning(f"Outage detected for monitor {monitor_id}")
                    return outage
                
                return active_outage
            
            else:
                # Check if there's an active outage that should be resolved
                active_outage = self.db.query(Outage).filter(
                    Outage.monitor_id == monitor_id,
                    Outage.end_time.is_(None)
                ).first()
                
                if active_outage:
                    active_outage.end_time = datetime.utcnow()
                    active_outage.status = "resolved"
                    active_outage.duration_minutes = (
                        active_outage.end_time - active_outage.start_time
                    ).total_seconds() / 60
                    try:
                        self.db.commit()
                    except Exception:
                        self.db.rollback()
                        raise
                    logger.info(f"Outage resolved for monitor {monitor_id}")
                
                return None
        
        except Exception as e:
            logger.error(f"Error detecting outages: {str(e)}")
            return None
    
    def get_current_status(self, monitor_id: int) -> Dict:
        """
        Get current status summary for a monitor
        """
        try:
            monitor = self.db.query(Monitor).filter(Monitor.id == monitor_id).first()
            latest_metric = self.db.query(MetricReading).filter(
                MetricReading.monitor_id == monitor_id
            ).order_by(MetricReading.timestamp.desc()).first()
            
            active_outage = self.db.query(Outage).filter(
                Outage.monitor_id == monitor_id,
                Outage.end_time.is_(None)
            ).first()
            
            return {
                "monitor_id": monitor_id,
                "name": monitor.name if monitor else "Unknown",
                "status": "down" if active_outage else "up",
                "latest_metric": {
                    "response_time_ms": latest_metric.response_time_ms if latest_metric else None,
                    "availability_percent": latest_metric.availability_percent if latest_metric else None,
                    "timestamp": latest_metric.timestamp.isoformat() if latest_metric else None
                } if latest_metric else None,
                "active_outage": {
                    "id": active_outage.id,
                    "start_time": active_outage.start_time.isoformat(),
                    "duration_minutes": (datetime.utcnow() - active_outage.start_time).total_seconds() / 60
                } if active_outage else None
            }
        
        except Exception as e:
            logger.error(f"Error getting current status: {str(e)}")
            return {}
