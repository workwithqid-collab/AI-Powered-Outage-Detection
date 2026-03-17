"""
Example test suite for the Outage Prediction System
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from datetime import datetime, timedelta

import os, sys
# ensure workspace root is on sys.path so that imports like `main` work
root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if root not in sys.path:
    sys.path.insert(0, root)

from main import app
import importlib, sys


# one-off test to confirm lazy report import doesn't crash when plotting
# libraries are absent


def test_scheduler_initialization_without_matplotlib(monkeypatch):
    # simulate missing matplotlib modules
    monkeypatch.setitem(sys.modules, 'matplotlib', None)
    monkeypatch.setitem(sys.modules, 'matplotlib.pyplot', None)
    monkeypatch.setitem(sys.modules, 'matplotlib.dates', None)
    # reload reporting service to ensure it reacts to missing imports
    import src.reporting.report_service as report_module
    importlib.reload(report_module)
    # importing scheduler should not raise
    from src.utils import scheduler as sched_module
    assert hasattr(sched_module, 'scheduler')
    # scheduler instance should be usable (start/stop no-op)
    sched_module.scheduler.start()
    sched_module.scheduler.stop()

from src.database.database import get_db, Base
from src.database.models import Monitor, MetricReading, OutagePrediction


# Test database setup
SQLALCHEMY_TEST_DATABASE_URL = "sqlite:///./test.db"

engine = create_engine(
    SQLALCHEMY_TEST_DATABASE_URL, connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base.metadata.create_all(bind=engine)


def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)


class TestHealthAndStatus:
    """Test health check and status endpoints"""
    
    def test_root_endpoint(self):
        response = client.get("/")
        # root now redirects to dashboard HTML page
        assert response.status_code == 200
        contents = response.text.lower()
        assert '<!doctype html>' in contents or '<html' in contents
        # verify that dashboard link exists in served page
        assert 'dashboard' in contents
    
    def test_health_check(self):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"
    
    def test_api_status(self):
        response = client.get("/api/status")
        assert response.status_code == 200
        assert "app_name" in response.json()


class TestMonitorAPI:
    """Test monitor API endpoints"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        # Create test monitor
        db = TestingSessionLocal()
        monitor = Monitor(
            monitor_id="test_monitor_1",
            name="Test Service",
            url="https://example.com",
            monitor_type="website",
            status="up"
        )
        db.add(monitor)
        db.commit()
        self.monitor_id = monitor.id
        db.close()
        
        yield
        
        # Cleanup
        db = TestingSessionLocal()
        db.query(Monitor).delete()
        db.commit()
        db.close()
    
    def test_list_monitors(self):
        response = client.get("/api/monitors/")
        assert response.status_code == 200
        assert "count" in response.json()
        assert "monitors" in response.json()
    
    def test_get_monitor(self):
        response = client.get(f"/api/monitors/{self.monitor_id}")
        assert response.status_code == 200
        assert response.json()["name"] == "Test Service"
    
    def test_get_nonexistent_monitor(self):
        response = client.get("/api/monitors/9999")
        assert response.status_code == 404
    
    def test_get_monitor_metrics(self):
        response = client.get(f"/api/monitors/{self.monitor_id}/metrics")
        assert response.status_code == 200
        assert "metrics" in response.json()

    def test_detailed_metrics_includes_ai_and_recommendations(self):
        response = client.get(f"/api/monitors/{self.monitor_id}/detailed-metrics")
        assert response.status_code == 200
        data = response.json()
        assert "ai_analysis" in data
        assert "recommendations" in data
        # recommendations should be a list (possibly empty)
        assert isinstance(data.get("recommendations"), list)
        # AI analysis should not include the old fallback message
        assert "AI analysis not available" not in data.get("ai_analysis", "")


class TestPredictionAPI:
    """Test prediction API endpoints"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        db = TestingSessionLocal()
        
        # Create test monitor
        monitor = Monitor(
            monitor_id="test_monitor_2",
            name="Test API",
            url="https://api.example.com",
            monitor_type="api",
            status="up"
        )
        db.add(monitor)
        db.flush()
        
        # Create test prediction
        prediction = OutagePrediction(
            monitor_id=monitor.id,
            prediction_time=datetime.utcnow(),
            predicted_outage_time=datetime.utcnow() + timedelta(hours=24),
            confidence_score=0.85,
            probability=0.85,
            severity_level="high",
            contributing_factors={"test": "factor"}
        )
        db.add(prediction)
        db.commit()
        self.prediction_id = prediction.id
        self.monitor_id = monitor.id
        db.close()
        
        yield
        
        # Cleanup
        db = TestingSessionLocal()
        db.query(OutagePrediction).delete()
        db.query(Monitor).delete()
        db.commit()
        db.close()
    
    def test_list_predictions(self):
        response = client.get("/api/predictions/")
        assert response.status_code == 200
        assert "predictions" in response.json()
    
    def test_get_prediction(self):
        response = client.get(f"/api/predictions/{self.prediction_id}")
        assert response.status_code == 200
        assert response.json()["confidence_score"] == 0.85


class TestReportAPI:
    """Test report API endpoints"""
    
    def test_list_reports(self):
        response = client.get("/api/reports/")
        assert response.status_code == 200
        assert "reports" in response.json()
    
    def test_current_statistics(self):
        response = client.get("/api/reports/statistics/current?days=30")
        assert response.status_code == 200
        assert "statistics" in response.json()
    
    def test_accuracy_metrics(self):
        response = client.get("/api/reports/accuracy/metrics")
        assert response.status_code == 200
        assert "accuracy_metrics" in response.json()

    def test_generate_ai_explanation_returns_empty_when_unconfigured(self):
        # service should return empty string when AI client isn't set up
        from src.reporting.report_service import ReportingService
        service = ReportingService(db=None)
        result = service.generate_ai_explanation({"total_monitors":0}, [])
        assert result == ""

    def test_view_and_download_report(self):
        # create a dummy report directly in test database
        from src.database.models import Report
        db = TestingSessionLocal()
        report = Report(
            report_type="daily",
            period_start=datetime.utcnow(),
            period_end=datetime.utcnow(),
            total_monitors=1,
            total_outages=0,
            total_downtime_minutes=0,
            average_response_time=100,
            availability_percent=99.9,
            prediction_accuracy=95.0,
            format_type="html",
            content="<h1>Test Report</h1>",
        )
        db.add(report)
        db.commit()
        rid = report.id
        db.close()

        # view html content
        resp = client.get(f"/api/reports/{rid}/view")
        assert resp.status_code == 200
        assert "Test Report" in resp.text

        # download pdf (should be convertible even if empty)
        resp2 = client.get(f"/api/reports/{rid}/download?format=pdf")
        assert resp2.status_code == 200
        assert resp2.headers.get("content-type", "").startswith("application/pdf")


class TestIntegration:
    """Integration tests"""
    
    def test_full_workflow(self):
        # Create monitor
        monitor_response = client.get("/api/monitors/")
        assert monitor_response.status_code == 200
        
        # Get predictions
        prediction_response = client.get("/api/predictions/")
        assert prediction_response.status_code == 200
        
        # Get reports
        report_response = client.get("/api/reports/")
        assert report_response.status_code == 200


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
