"""
Test script to verify report generation includes all data and charts
"""
import sys
import os

# Ensure workspace root is on sys.path for imports
root = os.path.abspath(os.path.dirname(__file__))
if root not in sys.path:
    sys.path.insert(0, root)

from datetime import datetime, timedelta
from src.reporting.report_service import ReportingService
from src.database.database import SessionLocal
from src.database.models import Monitor, MetricReading, Outage, OutagePrediction


def test_report_generation():
    """Test that generated reports contain all data and charts"""
    db = SessionLocal()
    
    try:
        # Use a unique monitor ID
        unique_id = f"test_mon_{int(datetime.utcnow().timestamp() * 1000)}"
        
        # Create test data
        test_monitor = Monitor(
            monitor_id=unique_id,
            name="Test Monitor",
            url="https://example.com",
            monitor_type="website",
            status="up"
        )
        db.add(test_monitor)
        db.flush()
        
        # Add metric readings
        for i in range(10):
            metric = MetricReading(
                monitor_id=test_monitor.id,
                timestamp=datetime.utcnow() - timedelta(hours=i),
                response_time_ms=100 + (i * 10),
                status_code=200,
                availability_percent=99.5 + (i * 0.1),
                error_count=0,
                success_count=100
            )
            db.add(metric)
        
        # Add outage
        outage = Outage(
            monitor_id=test_monitor.id,
            start_time=datetime.utcnow() - timedelta(hours=2),
            end_time=datetime.utcnow() - timedelta(hours=1),
            duration_minutes=60,
            status="resolved",
            reason="Database connection issue",
            impact_level="high"
        )
        db.add(outage)
        
        # Add prediction
        prediction = OutagePrediction(
            monitor_id=test_monitor.id,
            prediction_time=datetime.utcnow(),
            predicted_outage_time=datetime.utcnow() + timedelta(hours=6),
            confidence_score=0.85,
            severity_level="high",
            contributing_factors='{"warning_signs": ["High CPU", "Memory leak"], "root_causes": ["Database issue"], "preventive_actions": ["Restart service"]}'
        )
        db.add(prediction)
        db.commit()
        
        # Generate report
        service = ReportingService(db)
        
        # Calculate statistics
        stats = service.calculate_statistics(
            start_date=datetime.utcnow() - timedelta(days=1),
            end_date=datetime.utcnow()
        )
        
        # Get predictions
        predictions_data = db.query(OutagePrediction).all()
        predictions = [
            {
                "monitor_name": pred.monitor.name if pred.monitor else "Unknown",
                "predicted_outage_time": pred.predicted_outage_time.isoformat(),
                "confidence_score": pred.confidence_score,
                "severity_level": pred.severity_level,
                "contributing_factors": pred.contributing_factors
            }
            for pred in predictions_data
        ]
        
        # Generate HTML report
        html_report = service.generate_html_report(
            title="Test Daily Report",
            statistics=stats,
            predictions=predictions
        )
        
        # Verify report content
        checks = {
            "Title present": "Test Daily Report" in html_report,
            "Key metrics section": "Key Metrics Overview" in html_report,
            "Total monitors": str(stats.get('total_monitors', 0)) in html_report,
            "Total outages": str(stats.get('total_outages', 0)) in html_report,
            "Downtime included": str(stats.get('total_downtime_minutes', 0)) in html_report,
            "Response time included": "Response Time" in html_report,
            "Availability included": "Availability" in html_report,
            "Charts section": "System Trends" in html_report,
            "AI analysis section": "AI-Powered Analysis" in html_report,
            "Predictions section": "Critical Predictions" in html_report,
            "Base64 image data (charts)": "data:image/png;base64," in html_report,
            "Monitor name in predictions": "Test Monitor" in html_report,
            "Confidence score": "0.85" in html_report or "85.0%" in html_report,
            "Print styles included": "@media print" in html_report,
            "HTML closing tags": "</html>" in html_report
        }
        
        # Print results
        print("\n" + "="*60)
        print("REPORT GENERATION TEST RESULTS")
        print("="*60)
        
        all_passed = True
        for check_name, result in checks.items():
            status = "✓ PASS" if result else "✗ FAIL"
            print(f"{status}: {check_name}")
            if not result:
                all_passed = False
        
        print("="*60)
        
        # Print report size statistics
        report_size = len(html_report)
        print(f"\nReport Statistics:")
        print(f"  - Total HTML size: {report_size:,} bytes")
        print(f"  - Chart images embedded: {'Yes' if 'base64,' in html_report else 'No'}")
        print(f"  - Expected charts: 2 (Availability & Response Time)")
        print(f"  - AI analysis included: {'Yes' if len(html_report.split('AI-Powered Analysis')[1][:200]) > 50 else 'No'}")
        print(f"  - Predictions included: {len(predictions)}")
        
        if all_passed:
            print("\n✓ All checks passed! Report contains all data and charts.")
        else:
            print("\n✗ Some checks failed. Report may be incomplete.")
            print("\nFirst 2000 characters of report:")
            print(html_report[:2000])
        
        return all_passed
        
    finally:
        db.close()


if __name__ == "__main__":
    success = test_report_generation()
    sys.exit(0 if success else 1)
