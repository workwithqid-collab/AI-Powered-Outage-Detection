#!/usr/bin/env python
"""
Comprehensive Project Test Suite
Tests all major features of the RCA system
"""

import requests
import json
import sys
import time
from datetime import datetime

BASE_URL = "http://localhost:8000"

def print_header(title):
    """Print test section header"""
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}\n")

def test_api(name, method, endpoint, expected_status=200):
    """Test API endpoint"""
    try:
        url = f"{BASE_URL}{endpoint}"
        if method == "GET":
            response = requests.get(url)
        elif method == "POST":
            response = requests.post(url)
        else:
            return False, f"Unknown method {method}"
        
        success = response.status_code == expected_status
        status_icon = "✓" if success else "✗"
        
        print(f"{status_icon} {name}")
        print(f"  Status: {response.status_code}")
        print(f"  URL: {url}")
        
        if success and response.text:
            try:
                data = response.json()
                # Show summary
                if isinstance(data, dict):
                    keys = list(data.keys())[:3]
                    print(f"  Response: {keys}")
            except:
                pass
        
        return success, response
        
    except Exception as e:
        print(f"✗ {name}")
        print(f"  Error: {str(e)}")
        return False, str(e)

def main():
    print("\n")
    print("█" * 60)
    print("█  AI-POWERED OUTAGE PREDICTION SYSTEM - TEST SUITE  █")
    print("█" * 60)
    print(f"\nTest Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Server: {BASE_URL}\n")
    
    total_tests = 0
    passed_tests = 0
    
    # ==================== CORE ENDPOINTS ====================
    print_header("1. CORE API ENDPOINTS")
    
    tests = [
        ("Health Check", "GET", "/api/status", 200),
        ("Root Endpoint", "GET", "/", 200),
        ("Dashboard", "GET", "/dashboard", 200),
    ]
    
    for name, method, endpoint, expected in tests:
        success, response = test_api(name, method, endpoint, expected)
        total_tests += 1
        if success:
            passed_tests += 1
    
    # ==================== MONITORS ====================
    print_header("2. MONITORS MANAGEMENT")
    
    tests = [
        ("List Monitors", "GET", "/api/monitors/", 200),
        ("Monitor Status", "GET", "/api/monitors?status=up", 200),
    ]
    
    for name, method, endpoint, expected in tests:
        success, response = test_api(name, method, endpoint, expected)
        total_tests += 1
        if success:
            passed_tests += 1
            if endpoint == "/api/monitors/":
                try:
                    data = response.json()
                    print(f"    ℹ  Total Monitors: {data.get('count', 0)}")
                except:
                    pass
    
    # ==================== PREDICTIONS ====================
    print_header("3. PREDICTIONS")
    
    tests = [
        ("List Predictions", "GET", "/api/predictions/", 200),
        ("Recent Predictions", "GET", "/api/predictions?hours=24", 200),
    ]
    
    for name, method, endpoint, expected in tests:
        success, response = test_api(name, method, endpoint, expected)
        total_tests += 1
        if success:
            passed_tests += 1
            if "predictions" in endpoint:
                try:
                    data = response.json()
                    print(f"    ℹ  Total Predictions: {data.get('count', 0)}")
                except:
                    pass
    
    # ==================== REPORTS ====================
    print_header("4. REPORTING")
    
    tests = [
        ("List Reports", "GET", "/api/reports/", 200),
        ("Current Statistics", "GET", "/api/reports/statistics/current", 200),
        ("Accuracy Metrics", "GET", "/api/reports/accuracy/metrics", 200),
    ]
    
    for name, method, endpoint, expected in tests:
        success, response = test_api(name, method, endpoint, expected)
        total_tests += 1
        if success:
            passed_tests += 1
    
    # ==================== RCA ENDPOINTS ====================
    print_header("5. ROOT CAUSE ANALYSIS (RCA) - NEW FEATURE")
    
    tests = [
        ("RCA Summary - Critical", "GET", "/api/rca/summary/critical?hours=24", 200),
    ]
    
    for name, method, endpoint, expected in tests:
        success, response = test_api(name, method, endpoint, expected)
        total_tests += 1
        if success:
            passed_tests += 1
    
    # ==================== FRONTEND ASSETS ====================
    print_header("6. FRONTEND ASSETS")
    
    tests = [
        ("HTML Index", "GET", "/static/index.html", 200),
        ("RCA JS Module", "GET", "/static/js/rca-module.js", 200),
        ("RCA Styles", "GET", "/static/css/rca-styles.css", 200),
        ("Main App JS", "GET", "/static/js/app.js", 200),
        ("Main Styles", "GET", "/static/css/style.css", 200),
    ]
    
    for name, method, endpoint, expected in tests:
        success, response = test_api(name, method, endpoint, expected)
        total_tests += 1
        if success:
            passed_tests += 1
    
    # ==================== BACKGROUND TASKS ====================
    print_header("7. BACKGROUND TASK ENDPOINTS")
    
    # These check if endpoints exist (some may return 405 Method Not Allowed if not exposed)
    tests = [
        ("API Docs", "GET", "/docs", 200),
        ("ReDoc", "GET", "/redoc", 200),
    ]
    
    for name, method, endpoint, expected in tests:
        success, response = test_api(name, method, endpoint, expected)
        total_tests += 1
        if success:
            passed_tests += 1
    
    # ==================== SUMMARY ====================
    print_header("TEST SUMMARY")
    
    pass_rate = (passed_tests / total_tests * 100) if total_tests > 0 else 0
    
    print(f"Total Tests: {total_tests}")
    print(f"Passed: {passed_tests}")
    print(f"Failed: {total_tests - passed_tests}")
    print(f"Pass Rate: {pass_rate:.1f}%\n")
    
    if passed_tests == total_tests:
        print("✅ ALL TESTS PASSED - SYSTEM IS OPERATIONAL!\n")
        return 0
    elif pass_rate >= 80:
        print("⚠️  MOST TESTS PASSED - SYSTEM PARTIALLY OPERATIONAL\n")
        return 1
    else:
        print("❌ SIGNIFICANT FAILURES - SYSTEM HAS ISSUES\n")
        return 2

if __name__ == "__main__":
    try:
        exit_code = main()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nFatal error: {e}")
        sys.exit(2)
