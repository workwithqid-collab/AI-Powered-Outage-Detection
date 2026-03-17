"""
Database models for the Outage Prediction System
"""
from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, JSON, ForeignKey, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime

Base = declarative_base()


class Monitor(Base):
    """
    Resource/Monitor model - represents services being monitored (websites, APIs, servers)
    Follows Single Responsibility Principle: only manages monitor metadata
    """
    __tablename__ = "monitors"
    
    id = Column(Integer, primary_key=True, index=True)
    monitor_id = Column(String, unique=True, index=True)  # Site24x7 monitor ID
    name = Column(String, index=True)
    url = Column(String)
    monitor_type = Column(String)  # website, api, server, database
    status = Column(String)  # up, down, suspended
    threshold = Column(Float, default=99.5)  # SLA threshold
    
    # Resource categorization for better organization and filtering
    resource_category = Column(String, nullable=True, index=True, default="other")
    # Valid values: vm, sql_server, app_service, gateway, storage, cache, load_balancer, serverless, cdn, other
    
    last_sync = Column(DateTime, nullable=True)  # Last time synced from Site24x7
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    metric_readings = relationship("MetricReading", back_populates="monitor")
    outages = relationship("Outage", back_populates="monitor")
    predictions = relationship("OutagePrediction", back_populates="monitor")
    rca_data = relationship("RootCauseAnalysis", back_populates="monitor")


class MetricReading(Base):
    """
    Monitor metrics/readings - collects monitoring data points
    """
    __tablename__ = "metric_readings"
    
    id = Column(Integer, primary_key=True, index=True)
    monitor_id = Column(Integer, ForeignKey("monitors.id"), index=True)
    timestamp = Column(DateTime, index=True, default=datetime.utcnow)
    
    # Performance metrics
    response_time_ms = Column(Float)
    status_code = Column(Integer)
    availability_percent = Column(Float)
    error_count = Column(Integer, default=0)
    success_count = Column(Integer, default=0)
    
    # Additional metrics
    cpu_usage = Column(Float)
    memory_usage = Column(Float)
    disk_usage = Column(Float)
    network_latency = Column(Float)
    bandwidth_used = Column(Float)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    monitor = relationship("Monitor", back_populates="metric_readings")


class Outage(Base):
    """
    Outage records - actual outages that occurred
    """
    __tablename__ = "outages"
    
    id = Column(Integer, primary_key=True, index=True)
    monitor_id = Column(Integer, ForeignKey("monitors.id"), index=True)
    start_time = Column(DateTime, index=True)
    end_time = Column(DateTime, nullable=True)
    duration_minutes = Column(Float, nullable=True)
    status = Column(String)  # ongoing, resolved, partial
    reason = Column(Text, nullable=True)
    impact_level = Column(String)  # critical, high, medium, low
    affected_users_count = Column(Integer, default=0)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    monitor = relationship("Monitor", back_populates="outages")


class OutagePrediction(Base):
    """
    Outage predictions - ML predictions for future outages
    """
    __tablename__ = "outage_predictions"
    
    id = Column(Integer, primary_key=True, index=True)
    monitor_id = Column(Integer, ForeignKey("monitors.id"), index=True)
    prediction_time = Column(DateTime, index=True)  # When prediction was made
    predicted_outage_time = Column(DateTime, index=True)  # When outage is predicted to occur
    confidence_score = Column(Float)  # 0-1 confidence level
    probability = Column(Float)  # Probability of outage
    severity_level = Column(String)  # low, medium, high, critical
    
    # Additional prediction data
    contributing_factors = Column(JSON)  # Array of factors contributing to prediction
    model_version = Column(String)
    is_accurate = Column(Boolean, nullable=True)  # After outcome is known
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    monitor = relationship("Monitor", back_populates="predictions")


class Report(Base):
    """
    Generated reports
    """
    __tablename__ = "reports"
    
    id = Column(Integer, primary_key=True, index=True)
    report_type = Column(String)  # daily, weekly, monthly, custom
    period_start = Column(DateTime)
    period_end = Column(DateTime)
    
    # Statistics
    total_monitors = Column(Integer)
    total_outages = Column(Integer)
    total_downtime_minutes = Column(Float)
    average_response_time = Column(Float)
    availability_percent = Column(Float)
    prediction_accuracy = Column(Float, nullable=True)
    
    # Report content
    content = Column(Text)  # HTML or JSON content
    file_path = Column(String, nullable=True)  # Path to generated PDF/file
    format_type = Column(String)  # pdf, html, json
    
    created_at = Column(DateTime, default=datetime.utcnow)
    sent_at = Column(DateTime, nullable=True)
    
    recipients = Column(JSON)  # List of email recipients


class RootCauseAnalysis(Base):
    """
    Root Cause Analysis (RCA) data for outages and issues.
    Follows Single Responsibility Principle: only stores and manages RCA information.
    Maps directly to Site24x7 incident analysis data.
    """
    __tablename__ = "root_cause_analysis"
    
    id = Column(Integer, primary_key=True, index=True)
    monitor_id = Column(Integer, ForeignKey("monitors.id"), index=True)
    
    # RCA Classification (Site24x7 standard)
    incident_id = Column(String, unique=True, nullable=True)  # Site24x7 incident ID
    incident_type = Column(String)  # outage, degradation, error, timeout
    severity = Column(String)  # critical, high, medium, low
    
    # Timeline
    start_time = Column(DateTime, index=True)
    end_time = Column(DateTime, nullable=True)
    duration_minutes = Column(Float, nullable=True)
    
    # Root Cause Details (Structured data from Site24x7)
    root_cause_category = Column(String)  # app_error, db_issue, network, resource_exhaustion, config, third_party
    root_cause_description = Column(Text)  # Detailed explanation of what happened
    
    # Contributing Factors (JSON array)
    contributing_factors = Column(JSON)  # ["High CPU usage", "Database query timeout", ...]
    
    # Impact Analysis
    affected_services = Column(JSON)  # ["API Gateway", "Database", ...]
    affected_users_count = Column(Integer, nullable=True)
    api_calls_failed = Column(Integer, default=0)
    api_calls_succeeded = Column(Integer, default=0)
    error_rate_percent = Column(Float, nullable=True)
    
    # Resolution Details
    resolution_steps = Column(JSON)  # ["Restarted service", "Scaled up resources", ...]
    resolved_by = Column(String, nullable=True)  # Automation or manual
    resolution_notes = Column(Text, nullable=True)
    
    # Prevention (Preventive actions for future)
    preventive_actions = Column(JSON)  # ["Increase monitoring threshold", "Add more resources", ...]
    preventive_alerts_implemented = Column(Boolean, default=False)
    
    # Metrics snapshot during incident
    peak_cpu_usage = Column(Float, nullable=True)
    peak_memory_usage = Column(Float, nullable=True)
    peak_response_time_ms = Column(Float, nullable=True)
    min_availability_percent = Column(Float, nullable=True)
    
    # Status
    status = Column(String)  # open, investigating, resolved, closed
    is_recurring = Column(Boolean, default=False)  # Track recurring issues
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    monitor = relationship("Monitor", back_populates="rca_data")


class Alert(Base):
    """
    Alert history
    """
    __tablename__ = "alerts"
    
    id = Column(Integer, primary_key=True, index=True)
    monitor_id = Column(Integer, ForeignKey("monitors.id"), index=True)
    alert_type = Column(String)  # outage, prediction, threshold_breach
    severity = Column(String)  # low, medium, high, critical
    message = Column(Text)
    
    channels = Column(JSON)  # Which channels it was sent to
    is_sent = Column(Boolean, default=False)
    sent_at = Column(DateTime, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
