import os, sys

# ensure workspace root is on sys.path for imports
root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if root not in sys.path:
    sys.path.insert(0, root)

from src.reporting.report_service import ReportingService


def test_ai_explanation_empty_when_unconfigured():
    """ReportingService should return an empty string when no AI client exists"""
    service = ReportingService(db=None)
    assert service.generate_ai_explanation({'total_monitors': 0}, []) == ""
