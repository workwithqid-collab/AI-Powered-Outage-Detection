# API Documentation

## Base URL
```
http://localhost:8000/api
```

## Authentication
Currently, the API is open. For production, add API key authentication in the settings.

## Response Format
All responses are JSON formatted.

---

## Monitors Endpoints

### GET /monitors/
**Description**: List all monitors

**Query Parameters**: None

**Response**:
```json
{
  "count": 5,
  "monitors": [
    {
      "id": 1,
      "monitor_id": "site24x7_123456",
      "name": "Production API",
      "url": "https://api.example.com",
      "monitor_type": "api",
      "status": "up",
      "created_at": "2024-03-05T10:00:00",
      "updated_at": "2024-03-05T11:00:00"
    }
  ]
}
```

### GET /monitors/{monitor_id}
**Description**: Get specific monitor details

**Path Parameters**:
- `monitor_id` (int): Monitor ID

**Response**:
```json
{
  "id": 1,
  "monitor_id": "site24x7_123456",
  "name": "Production API",
  "url": "https://api.example.com",
  "monitor_type": "api",
  "status": "up",
  "threshold": 99.5,
  "created_at": "2024-03-05T10:00:00",
  "updated_at": "2024-03-05T11:00:00"
}
```

### GET /monitors/{monitor_id}/metrics
**Description**: Get metrics for a monitor

**Path Parameters**:
- `monitor_id` (int): Monitor ID

**Query Parameters**:
- `hours` (int, default: 24): Last N hours of data
- `limit` (int, default: 100): Max results

**Response**:
```json
{
  "monitor_id": 1,
  "monitor_name": "Production API",
  "period_hours": 24,
  "count": 50,
  "metrics": [
    {
      "id": 1,
      "timestamp": "2024-03-05T11:00:00",
      "response_time_ms": 145.5,
      "status_code": 200,
      "availability_percent": 100.0,
      "error_count": 0,
      "success_count": 100,
      "cpu_usage": 25.5,
      "memory_usage": 512.0,
      "disk_usage": 45.2
    }
  ]
}
```

### GET /monitors/{monitor_id}/status
**Description**: Get current status of a monitor

**Path Parameters**:
- `monitor_id` (int): Monitor ID

**Response**:
```json
{
  "monitor_id": 1,
  "name": "Production API",
  "status": "up",
  "latest_metric": {
    "response_time_ms": 145.5,
    "availability_percent": 100.0,
    "timestamp": "2024-03-05T11:00:00"
  },
  "active_outage": null
}
```

### POST /monitors/sync
**Description**: Sync monitors from Site24x7

**Request**: No body required

**Response**:
```json
{
  "message": "Monitors synced successfully",
  "synced_count": 10
}
```

### POST /monitors/{monitor_id}/collect-metrics
**Description**: Manually trigger metric collection for a monitor

**Path Parameters**:
- `monitor_id` (int): Monitor ID

**Response**:
```json
{
  "message": "Metrics collected successfully",
  "metric": {
    "id": 200,
    "timestamp": "2024-03-05T11:05:00",
    "response_time_ms": 142.3,
    "availability_percent": 100.0
  }
}
```

---

## Predictions Endpoints

### GET /predictions/
**Description**: Get recent predictions

**Query Parameters**:
- `monitor_id` (int, optional): Filter by monitor
- `hours` (int, default: 24): Last N hours
- `limit` (int, default: 10): Max results

**Response**:
```json
{
  "count": 3,
  "predictions": [
    {
      "id": 1,
      "monitor_id": 1,
      "monitor_name": "Production API",
      "prediction_time": "2024-03-05T10:00:00",
      "predicted_outage_time": "2024-03-06T10:00:00",
      "confidence_score": 0.85,
      "probability": 0.85,
      "severity_level": "high",
      "contributing_factors": {
        "response_time_trend": "increasing",
        "error_rate": "elevated"
      },
      "model_version": "1.0"
    }
  ]
}
```

### GET /predictions/{prediction_id}
**Description**: Get specific prediction details

**Path Parameters**:
- `prediction_id` (int): Prediction ID

**Response**:
```json
{
  "id": 1,
  "monitor_id": 1,
  "monitor_name": "Production API",
  "prediction_time": "2024-03-05T10:00:00",
  "predicted_outage_time": "2024-03-06T10:00:00",
  "confidence_score": 0.85,
  "probability": 0.85,
  "severity_level": "high",
  "contributing_factors": {...},
  "model_version": "1.0",
  "is_accurate": true
}
```

### POST /predictions/predict/{monitor_id}
**Description**: Manually trigger prediction for a monitor

**Path Parameters**:
- `monitor_id` (int): Monitor ID

**Query Parameters**:
- `hours_ahead` (int, default: 24): Predict N hours ahead

**Response**:
```json
{
  "message": "Prediction created successfully",
  "prediction": {
    "id": 1,
    "monitor_id": 1,
    "predicted_outage_time": "2024-03-06T10:00:00",
    "confidence_score": 0.85,
    "severity_level": "high",
    "contributing_factors": {...}
  }
}
```

### POST /predictions/predict-all
**Description**: Run predictions for all monitors

**Response**:
```json
{
  "message": "Predictions completed",
  "predictions_created": 5
}
```

### GET /predictions/accuracy/overall
**Description**: Get overall prediction accuracy metrics

**Response**:
```json
{
  "accuracy_percent": 78.5,
  "accuracy_decimal": 0.785
}
```

---

## Reports Endpoints

### GET /reports/
**Description**: Get recent reports

**Query Parameters**:
- `report_type` (string, optional): Filter by type (daily, weekly, monthly, custom)
- `limit` (int, default: 10): Max results

**Response**:
```json
{
  "count": 5,
  "reports": [
    {
      "id": 1,
      "report_type": "daily",
      "period_start": "2024-03-04T00:00:00",
      "period_end": "2024-03-05T00:00:00",
      "total_monitors": 10,
      "total_outages": 2,
      "total_downtime_minutes": 45.5,
      "average_response_time": 156.2,
      "availability_percent": 99.5,
      "prediction_accuracy": 82.3,
      "format_type": "html",
      "created_at": "2024-03-05T09:00:00"
    }
  ]
}
```

### GET /reports/{report_id}
**Description**: Get specific report details

**Path Parameters**:
- `report_id` (int): Report ID

**Response**:
```json
{
  "id": 1,
  "report_type": "daily",
  "period_start": "2024-03-04T00:00:00",
  "period_end": "2024-03-05T00:00:00",
  "total_monitors": 10,
  "total_outages": 2,
  "total_downtime_minutes": 45.5,
  "average_response_time": 156.2,
  "availability_percent": 99.5,
  "prediction_accuracy": 82.3,
  "content_length": 48392,
  "format_type": "html",
  "created_at": "2024-03-05T09:00:00",
  "sent_at": null
}
```

### GET /reports/{report_id}/view
**Description**: View report content

**Path Parameters**:
- `report_id` (int): Report ID

**Response**: HTML content if format is html, JSON if format is json

### POST /reports/generate-daily
**Description**: Generate daily report manually

**Response**:
```json
{
  "message": "Daily report generated successfully",
  "report": {
    "id": 2,
    "report_type": "daily",
    "period_start": "2024-03-05T00:00:00",
    "period_end": "2024-03-06T00:00:00",
    "total_monitors": 10,
    "total_outages": 1,
    "availability_percent": 99.8,
    "created_at": "2024-03-06T09:00:00"
  }
}
```

### GET /reports/statistics/current
**Description**: Get current monitoring statistics

**Query Parameters**:
- `monitor_id` (int, optional): Filter by monitor
- `days` (int, default: 30): Period in days

**Response**:
```json
{
  "period_days": 30,
  "statistics": {
    "period": {
      "start_date": "2024-02-04T00:00:00",
      "end_date": "2024-03-06T00:00:00"
    },
    "total_monitors": 10,
    "total_outages": 5,
    "total_downtime_minutes": 120.5,
    "average_response_time_ms": 165.3,
    "average_availability_percent": 99.2,
    "sla_compliance": 98.8
  }
}
```

### GET /reports/accuracy/metrics
**Description**: Get prediction accuracy metrics

**Response**:
```json
{
  "accuracy_metrics": {
    "total_predictions": 100,
    "correct_predictions": 82,
    "false_positives": 5,
    "true_positives": 82,
    "accuracy_percent": 82.0,
    "precision_percent": 94.25
  }
}
```

---

## System Endpoints

### GET /
**Description**: Root endpoint with API information

**Response**:
```json
{
  "name": "AI-Powered Outage Prediction System",
  "version": "1.0.0",
  "status": "running",
  "docs": "/docs",
  "openapi": "/openapi.json"
}
```

### GET /health
**Description**: Health check endpoint

**Response**:
```json
{
  "status": "healthy",
  "timestamp": "2024-03-06T11:05:00.123456"
}
```

### GET /api/status
**Description**: API status and configuration

**Response**:
```json
{
  "app_name": "AI-Powered Outage Prediction System",
  "version": "1.0.0",
  "debug": false,
  "endpoints": {
    "monitors": "/api/monitors",
    "predictions": "/api/predictions",
    "reports": "/api/reports"
  }
}
```

---

## Error Responses

### 404 Not Found
```json
{
  "detail": "Monitor not found"
}
```

### 400 Bad Request
```json
{
  "detail": "Failed to collect metrics"
}
```

### 500 Internal Server Error
```json
{
  "detail": "Internal server error"
}
```

---

## Common Use Cases

### 1. Get all monitors and their status
```bash
curl http://localhost:8000/api/monitors/
```

### 2. Check metrics for a specific monitor (last 24 hours)
```bash
curl "http://localhost:8000/api/monitors/1/metrics?hours=24&limit=50"
```

### 3. Get high-confidence predictions
```bash
curl http://localhost:8000/api/predictions/
```

### 4. Check prediction accuracy
```bash
curl http://localhost:8000/api/predictions/accuracy/overall
```

### 5. Get SLA compliance report
```bash
curl "http://localhost:8000/api/reports/statistics/current?days=30"
```

### 6. Download HTML report
```bash
curl http://localhost:8000/api/reports/1/view > report.html
```

---

## Rate Limiting
Currently, there is no rate limiting. Implement in production using middleware.

## Pagination
Use `limit` parameter to control result size.

## Filtering
Use query parameters to filter results by monitor_id, hours, report_type, etc.

---

For interactive API documentation, navigate to:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
