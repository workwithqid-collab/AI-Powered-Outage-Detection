"""
Root Cause Analysis (RCA) Service
Handles RCA data fetching, processing, and storage.
Follows Single Responsibility Principle: only manages RCA logic.
Maps Site24x7 incident data to structured RCA information.
"""
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from sqlalchemy.orm import Session
import json

from src.database.models import RootCauseAnalysis, Monitor, Outage
from src.api.site24x7_client import site24x7_client

logger = logging.getLogger(__name__)


class RCAService:
    """
    Service for managing Root Cause Analysis data.
    Responsible for:
    - Fetching RCA data from Site24x7
    - Parsing and structuring RCA information
    - Storing RCA in database with atomicity
    - Providing RCA data to API
    """

    def __init__(self, db: Session):
        self.db = db

    async def fetch_and_store_rca_for_monitor(self, monitor_id: int) -> Optional[RootCauseAnalysis]:
        """
        Fetch RCA data from Site24x7 for a specific monitor and store it.
        Implements atomicity: either all data is saved or none.
        """
        try:
            monitor = self.db.query(Monitor).filter(Monitor.id == monitor_id).first()
            if not monitor:
                logger.warning(f"Monitor {monitor_id} not found")
                return None

            # Fetch incident data from Site24x7
            incidents_data = await site24x7_client.get_incidents(monitor.monitor_id)
            if not incidents_data:
                logger.info(f"No incidents found for monitor {monitor.name}")
                return None

            # Process most recent incident
            most_recent_incident = incidents_data[0] if isinstance(incidents_data, list) else incidents_data
            rca_record = self._parse_site24x7_incident_to_rca(most_recent_incident, monitor_id)

            if rca_record:
                # Use transaction context for atomicity
                with self.db.begin():
                    self.db.add(rca_record)
                logger.info(f"Stored RCA data for monitor {monitor.name}")
                return rca_record

            return None

        except Exception as e:
            logger.error(f"Error fetching RCA for monitor {monitor_id}: {str(e)}")
            return None

    def _parse_site24x7_incident_to_rca(self, incident: Dict, monitor_id: int) -> Optional[RootCauseAnalysis]:
        """
        Parse Site24x7 incident data and structure it as RCA.
        Maps Site24x7 fields to our RCA model following standard incident analysis format.
        """
        try:
            # Extract incident metadata
            incident_id = incident.get("incident_id") or incident.get("id")
            
            # Determine incident type
            incident_type = incident.get("incident_type", "outage")
            if incident.get("type"):
                event_type_map = {
                    "DOWN": "outage",
                    "TROUBLE": "degradation",
                    "ERROR": "error",
                    "TIMEOUT": "timeout"
                }
                incident_type = event_type_map.get(incident.get("type"), "outage")

            # Convert timestamps
            start_time_str = incident.get("start_time") or incident.get("created_time")
            start_time = self._parse_timestamp(start_time_str) if start_time_str else datetime.utcnow()
            
            end_time_str = incident.get("end_time") or incident.get("resolved_time")
            end_time = self._parse_timestamp(end_time_str) if end_time_str else None
            
            # Calculate duration
            duration_minutes = None
            if end_time:
                duration_minutes = (end_time - start_time).total_seconds() / 60

            # Extract root cause information
            root_cause_description = incident.get("reason") or incident.get("summary") or "Incident detected"
            
            # Map Site24x7 root cause categories
            root_cause_category = self._map_root_cause_category(
                incident.get("root_cause", incident.get("reason", ""))
            )

            # Extract contributing factors
            contributing_factors = self._extract_contributing_factors(incident)

            # Impact analysis
            affected_services = self._extract_affected_services(incident)
            affected_users = incident.get("affected_user_count") or incident.get("affected_users")
            error_rate = incident.get("error_rate") or self._calculate_error_rate(incident)
            
            api_calls_failed = incident.get("failed_count", 0)
            api_calls_succeeded = incident.get("success_count", 0)

            # Resolution information
            resolution_steps = self._extract_resolution_steps(incident)
            resolution_notes = incident.get("resolution", incident.get("notes"))
            resolved_by = incident.get("resolved_by") or ("Automatic" if incident.get("auto_resolved") else "Manual")

            # Preventive actions
            preventive_actions = incident.get("preventive_measures") or self._suggest_preventive_actions(incident)
            preventive_alerts = isinstance(preventive_actions, list) and len(preventive_actions) > 0

            # Determine status
            status = "closed" if end_time else "investigating"
            if incident.get("is_recurring"):
                status = "open"  # Keep recurring issues open for attention

            # Peak metrics during incident
            peak_cpu = incident.get("peak_cpu_usage")
            peak_memory = incident.get("peak_memory_usage")
            peak_response_time = incident.get("peak_response_time")
            min_availability = incident.get("min_availability_percent")

            # Check if recurring
            is_recurring = incident.get("is_recurring", False)

            # Create RCA record
            rca = RootCauseAnalysis(
                monitor_id=monitor_id,
                incident_id=str(incident_id) if incident_id else None,
                incident_type=incident_type,
                severity=incident.get("severity", "high").lower(),
                start_time=start_time,
                end_time=end_time,
                duration_minutes=duration_minutes,
                root_cause_category=root_cause_category,
                root_cause_description=root_cause_description,
                contributing_factors=json.dumps(contributing_factors) if isinstance(contributing_factors, list) else contributing_factors,
                affected_services=json.dumps(affected_services) if isinstance(affected_services, list) else affected_services,
                affected_users_count=affected_users,
                api_calls_failed=api_calls_failed if api_calls_failed else 0,
                api_calls_succeeded=api_calls_succeeded if api_calls_succeeded else 0,
                error_rate_percent=error_rate,
                resolution_steps=json.dumps(resolution_steps) if isinstance(resolution_steps, list) else resolution_steps,
                resolved_by=resolved_by,
                resolution_notes=resolution_notes,
                preventive_actions=json.dumps(preventive_actions) if isinstance(preventive_actions, list) else preventive_actions,
                preventive_alerts_implemented=preventive_alerts,
                peak_cpu_usage=peak_cpu,
                peak_memory_usage=peak_memory,
                peak_response_time_ms=peak_response_time,
                min_availability_percent=min_availability,
                status=status,
                is_recurring=is_recurring,
            )

            return rca

        except Exception as e:
            logger.error(f"Error parsing Site24x7 incident data: {str(e)}")
            return None

    def _parse_timestamp(self, timestamp_str: str) -> Optional[datetime]:
        """Parse various timestamp formats from Site24x7"""
        if not timestamp_str:
            return None

        formats = [
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%SZ",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d %H:%M:%S.%f",
        ]

        for fmt in formats:
            try:
                return datetime.strptime(str(timestamp_str)[:19], fmt)
            except (ValueError, TypeError):
                continue

        logger.warning(f"Could not parse timestamp: {timestamp_str}")
        return None

    def _map_root_cause_category(self, reason_text: str) -> str:
        """
        Map incident reason to standard root cause categories.
        Categories follow Site24x7 standard classification.
        """
        if not reason_text:
            return "unknown"

        reason_lower = reason_text.lower()

        # Database issues
        if any(x in reason_lower for x in ["database", "db", "query", "sql", "connection", "pool"]):
            return "db_issue"

        # Network/connectivity
        if any(x in reason_lower for x in ["network", "connectivity", "dns", "timeout", "unreachable", "connection refused"]):
            return "network"

        # Resource exhaustion
        if any(x in reason_lower for x in ["cpu", "memory", "disk", "resource", "exhausted", "limit", "quota"]):
            return "resource_exhaustion"

        # Application errors
        if any(x in reason_lower for x in ["error", "exception", "crash", "failure", "failed", "500", "stack overflow"]):
            return "app_error"

        # Configuration
        if any(x in reason_lower for x in ["config", "configuration", "setting", "parameter", "deprecated"]):
            return "config"

        # Third-party dependencies
        if any(x in reason_lower for x in ["third-party", "dependency", "external", "vendor", "api", "service"]):
            return "third_party"

        return "other"

    def _extract_contributing_factors(self, incident: Dict) -> List[str]:
        """Extract contributing factors from incident data"""
        factors = []

        # Metrics-based factors
        if incident.get("peak_cpu_usage", 0) > 80:
            factors.append(f"High CPU usage (Peak: {incident.get('peak_cpu_usage')}%)")
        if incident.get("peak_memory_usage", 0) > 80:
            factors.append(f"High memory usage (Peak: {incident.get('peak_memory_usage')}%)")
        if incident.get("peak_response_time", 0) > 5000:
            factors.append(f"Slow response times (Peak: {incident.get('peak_response_time')}ms)")
        if incident.get("error_rate", 0) > 5:
            factors.append(f"High error rate ({incident.get('error_rate')}%)")

        # Explicit contributing factors
        if incident.get("contributing_factors"):
            if isinstance(incident["contributing_factors"], list):
                factors.extend(incident["contributing_factors"])
            else:
                factors.append(str(incident["contributing_factors"]))

        # From reason/description
        if incident.get("reason"):
            factors.append(incident["reason"])

        return factors if factors else ["Root cause under investigation"]

    def _extract_affected_services(self, incident: Dict) -> List[str]:
        """Extract list of affected services"""
        services = []

        if incident.get("affected_services"):
            if isinstance(incident["affected_services"], list):
                services = incident["affected_services"]
            else:
                services = [str(incident["affected_services"])]

        if not services and incident.get("service_name"):
            services = [incident["service_name"]]

        return services if services else ["Primary service"]

    def _extract_resolution_steps(self, incident: Dict) -> List[str]:
        """Extract resolution steps taken"""
        steps = []

        if incident.get("resolution"):
            steps.append(incident["resolution"])

        if incident.get("resolution_steps"):
            if isinstance(incident["resolution_steps"], list):
                steps.extend(incident["resolution_steps"])
            else:
                steps.append(str(incident["resolution_steps"]))

        # Infer from incident type and status
        if incident.get("auto_resolved"):
            steps.append("Automatic recovery triggered")
        if incident.get("notification_sent"):
            steps.append("Incident notification sent to team")
        if incident.get("escalated"):
            steps.append("Issue escalated to specialized team")

        return steps if steps else ["Incident detection and alert"]

    def _suggest_preventive_actions(self, incident: Dict) -> List[str]:
        """Suggest preventive actions based on incident characteristics"""
        actions = []

        root_cause = self._map_root_cause_category(incident.get("reason", ""))

        if root_cause == "resource_exhaustion":
            actions.extend([
                "Increase resource allocation (CPU/Memory)",
                "Implement auto-scaling policies",
                "Monitor resource usage proactively",
                "Set lower thresholds for alerts"
            ])
        elif root_cause == "db_issue":
            actions.extend([
                "Optimize database queries",
                "Increase database connection pool",
                "Implement database backup/recovery plan",
                "Add read replicas for load distribution"
            ])
        elif root_cause == "network":
            actions.extend([
                "Review network configuration",
                "Increase network bandwidth",
                "Implement failover mechanisms",
                "Enhance DNS resolution reliability"
            ])
        elif root_cause == "app_error":
            actions.extend([
                "Review application logs and code",
                "Increase test coverage",
                "Implement better error handling",
                "Deploy fix and monitor closely"
            ])

        return actions if actions else ["Review incident details and implement preventive measures"]

    def _calculate_error_rate(self, incident: Dict) -> Optional[float]:
        """Calculate error rate from incident metrics"""
        failed = incident.get("failed_count", 0)
        success = incident.get("success_count", 0)

        if failed + success > 0:
            return (failed / (failed + success)) * 100

        return None

    async def get_rca_for_monitor(self, monitor_id: int, limit: int = 10) -> List[RootCauseAnalysis]:
        """Get RCA history for a monitor"""
        try:
            rcas = self.db.query(RootCauseAnalysis).filter(
                RootCauseAnalysis.monitor_id == monitor_id
            ).order_by(RootCauseAnalysis.start_time.desc()).limit(limit).all()

            return rcas
        except Exception as e:
            logger.error(f"Error fetching RCA history: {str(e)}")
            return []

    async def get_latest_rca(self, monitor_id: int) -> Optional[RootCauseAnalysis]:
        """Get the latest RCA record for a monitor"""
        try:
            rca = self.db.query(RootCauseAnalysis).filter(
                RootCauseAnalysis.monitor_id == monitor_id
            ).order_by(RootCauseAnalysis.start_time.desc()).first()

            return rca
        except Exception as e:
            logger.error(f"Error fetching latest RCA: {str(e)}")
            return None

    def get_rca_summary(self, rca: RootCauseAnalysis) -> Dict:
        """
        Generate a human-readable RCA summary for display.
        Formats RCA data for frontend presentation.
        """
        try:
            # Parse JSON fields
            contributing_factors = rca.contributing_factors
            if isinstance(contributing_factors, str):
                try:
                    contributing_factors = json.loads(contributing_factors)
                except:
                    contributing_factors = [contributing_factors]

            affected_services = rca.affected_services
            if isinstance(affected_services, str):
                try:
                    affected_services = json.loads(affected_services)
                except:
                    affected_services = [affected_services]

            resolution_steps = rca.resolution_steps
            if isinstance(resolution_steps, str):
                try:
                    resolution_steps = json.loads(resolution_steps)
                except:
                    resolution_steps = [resolution_steps]

            preventive_actions = rca.preventive_actions
            if isinstance(preventive_actions, str):
                try:
                    preventive_actions = json.loads(preventive_actions)
                except:
                    preventive_actions = [preventive_actions]

            return {
                "id": rca.id,
                "incident_id": rca.incident_id,
                "incident_type": rca.incident_type,
                "severity": rca.severity,
                "start_time": rca.start_time.isoformat() if rca.start_time else None,
                "end_time": rca.end_time.isoformat() if rca.end_time else None,
                "duration_minutes": round(rca.duration_minutes, 2) if rca.duration_minutes else None,
                "root_cause_category": rca.root_cause_category,
                "root_cause_description": rca.root_cause_description,
                "contributing_factors": contributing_factors,
                "affected_services": affected_services,
                "affected_users_count": rca.affected_users_count,
                "api_calls_failed": rca.api_calls_failed,
                "api_calls_succeeded": rca.api_calls_succeeded,
                "error_rate_percent": round(rca.error_rate_percent, 2) if rca.error_rate_percent else None,
                "resolution_steps": resolution_steps,
                "resolved_by": rca.resolved_by,
                "resolution_notes": rca.resolution_notes,
                "preventive_actions": preventive_actions,
                "peak_cpu_usage": rca.peak_cpu_usage,
                "peak_memory_usage": rca.peak_memory_usage,
                "peak_response_time_ms": rca.peak_response_time_ms,
                "min_availability_percent": rca.min_availability_percent,
                "status": rca.status,
                "is_recurring": rca.is_recurring,
                "created_at": rca.created_at.isoformat() if rca.created_at else None,
            }
        except Exception as e:
            logger.error(f"Error generating RCA summary: {str(e)}")
            return {}
