"""
Background tasks and scheduling
"""
import logging
import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime

from config.settings import settings
from src.database.database import SessionLocal
from src.monitoring.monitor_service import MonitoringService
from src.prediction.prediction_service import OutagePredictionService
# ReportingService is imported lazily inside the job method to avoid
# pulling in heavy dependencies (matplotlib) on module import. This keeps
# the scheduler from failing if the reporting library isn't installed.
#
# The original import caused a `No module named 'matplotlib'` error during
# startup when the environment didn't have matplotlib. Moving the import
# inside the job keeps the scheduler lightweight and adheres to the
# dependency inversion principle (part of SOLID).

logger = logging.getLogger(__name__)


class BackgroundTaskScheduler:
    """
    Manages background tasks and scheduling
    """
    
    def __init__(self):
        self.scheduler = AsyncIOScheduler()
    
    def start(self):
        """
        Start the scheduler
        """
        logger.info("Starting background task scheduler...")
        
        # Schedule monitoring tasks
        self.scheduler.add_job(
            self.collect_all_metrics,
            IntervalTrigger(seconds=settings.MONITORING_INTERVAL_SECONDS),
            id="collect_metrics",
            name="Collect metrics from all monitors"
        )
        
        # Schedule prediction tasks
        self.scheduler.add_job(
            self.predict_outages,
            IntervalTrigger(hours=1),
            id="predict_outages",
            name="Run outage predictions"
        )
        
        # Schedule report generation
        self.scheduler.add_job(
            self.generate_daily_report,
            CronTrigger(hour=settings.REPORT_GENERATION_HOUR, minute=0),
            id="daily_report",
            name="Generate daily report"
        )
        
        # Schedule monitor syncing from Site24x7
        self.scheduler.add_job(
            self.sync_monitors,
            IntervalTrigger(hours=6),
            id="sync_monitors",
            name="Sync monitors from Site24x7"
        )
        
        # Schedule outage detection
        self.scheduler.add_job(
            self.detect_outages,
            IntervalTrigger(seconds=60),
            id="detect_outages",
            name="Detect active outages"
        )
        
        self.scheduler.start()
        logger.info("Background task scheduler started successfully")
    
    async def collect_all_metrics(self):
        """
        Collect metrics from all monitors
        """
        try:
            logger.info("Starting metric collection...")
            db = SessionLocal()
            
            service = MonitoringService(db)
            count = await service.collect_all_metrics()
            
            logger.info(f"Collected metrics from {count} monitors")
            db.close()
        
        except Exception as e:
            logger.error(f"Error in metric collection: {str(e)}")
    
    async def predict_outages(self):
        """
        Run outage predictions for all monitors
        """
        try:
            logger.info("Starting outage predictions...")
            db = SessionLocal()
            
            service = OutagePredictionService(db)
            count = await service.predict_all_monitors()
            
            logger.info(f"Created {count} predictions")
            db.close()
        
        except Exception as e:
            logger.error(f"Error in outage prediction: {str(e)}")
    
    async def generate_daily_report(self):
        """
        Generate daily report
        """
        try:
            logger.info("Generating daily report...")
            db = SessionLocal()
            
            # import here so that missing plotting libraries don't prevent
            # the scheduler from starting.  This follows SRP: scheduler only
            # coordinates tasks, reporting logic stays in its own module.
            from src.reporting.report_service import ReportingService
            service = ReportingService(db)
            report = service.generate_daily_report()
            
            if report:
                logger.info(f"Daily report generated: Report ID {report.id}")
            else:
                logger.warning("Failed to generate daily report")
            
            db.close()
        
        except Exception as e:
            logger.error(f"Error generating daily report: {str(e)}")
    
    async def sync_monitors(self):
        """
        Sync monitors from Site24x7
        """
        try:
            logger.info("Syncing monitors from Site24x7...")
            db = SessionLocal()
            
            service = MonitoringService(db)
            count = await service.sync_monitors_from_site24x7()
            
            logger.info(f"Synced {count} monitors from Site24x7")
            db.close()
        
        except Exception as e:
            logger.error(f"Error syncing monitors: {str(e)}")
    
    async def detect_outages(self):
        """
        Detect active outages
        """
        try:
            db = SessionLocal()
            
            from src.database.models import Monitor
            monitors = db.query(Monitor).all()
            
            service = MonitoringService(db)
            outage_count = 0
            
            for monitor in monitors:
                outage = service.detect_outages(monitor.id)
                if outage:
                    outage_count += 1
            
            if outage_count > 0:
                logger.warning(f"Detected {outage_count} active outages")
            
            db.close()
        
        except Exception as e:
            logger.error(f"Error detecting outages: {str(e)}")
    
    def stop(self):
        """
        Stop the scheduler
        """
        logger.info("Stopping background task scheduler...")
        self.scheduler.shutdown()
        logger.info("Background task scheduler stopped")


# Global scheduler instance
scheduler = BackgroundTaskScheduler()
