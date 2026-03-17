# AI-Powered Outage Prediction System

Similar to **Site24x7**, this is an intelligent monitoring and outage prediction system that combines real-time monitoring with machine learning-based predictive analytics powered by Azure OpenAI.

## Features

- **Real-time Monitoring**: Monitor multiple resources (websites, APIs, servers, databases)
- **Outage Prediction**: Predictive analytics using ML models and Azure OpenAI GPT-4 to predict outages 24 hours in advance
- **Site24x7 Integration**: Seamlessly integrates with Site24x7 APIs to fetch monitoring data
- **Intelligent Reports**: Generates comprehensive daily reports with insights and recommendations
- **REST API**: Full-featured REST API for integration with other systems
- **Scalable Architecture**: Built with FastAPI, SQLAlchemy, and PostgreSQL
- **Background Tasks**: Automated scheduling for metric collection, predictions, and reporting
- **Alert System**: Configurable alerts (email, Slack, webhooks) for critical events

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     FastAPI Application                      │
├─────────────────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────┐  ┌─────────────────┐   │
│  │  Monitoring  │  │ Prediction   │  │   Reporting     │   │
│  │   Service    │  │   Service    │  │    Service      │   │
│  └──────────────┘  └──────────────┘  └─────────────────┘   │
│         ▲                 ▲                    ▲              │
│         └─────────────────┼────────────────────┘              │
│                     ┌─────▼───────┐                          │
│                     │  Database   │                          │
│                     │ (PostgreSQL)│                          │
│                     └─────┬───────┘                          │
└──────────────────────────┼──────────────────────────────────┘
                           │
                ┌──────────┼──────────┐
                │          │          │
            ┌───▼───┐  ┌──▼──┐  ┌───▼────┐
            │Site24x7   Azure   Alerts   │
            │  API   │  OpenAI│ System   │
            └───────┘  └──────┘  └────────┘
```

## Project Structure

```
AI_Integration-Outages_Prediction/
├── src/
│   ├── api/                    # REST API routes
│   │   ├── monitor_routes.py
│   │   ├── prediction_routes.py
│   │   ├── report_routes.py
│   │   └── site24x7_client.py
│   ├── monitoring/             # Monitoring service
│   │   └── monitor_service.py
│   ├── prediction/             # ML prediction service
│   │   └── prediction_service.py
│   ├── reporting/              # Report generation
│   │   └── report_service.py
│   ├── database/               # Database models & connection
│   │   ├── models.py
│   │   └── database.py
│   └── utils/                  # Utilities
│       ├── helpers.py
│       └── scheduler.py
├── config/
│   └── settings.py             # Configuration
├── models/                     # ML models storage
├── logs/                       # Application logs
├── tests/                      # Test files
├── main.py                     # FastAPI application
├── requirements.txt            # Python dependencies
├── docker-compose.yml          # Docker Compose setup
├── Dockerfile                  # Docker image
└── README.md                   # This file
```

## Installation

### Prerequisites

- Python 3.9+
- PostgreSQL 12+
- Azure OpenAI API access
- Site24x7 API key

### Local Setup

1. **Clone and navigate to the project**:
```bash
cd d:\Python\AI_Integration-Outages_Prediction
```

2. **Create virtual environment**:
```bash
python -m venv venv
venv\Scripts\activate
```

3. **Install dependencies**:
```bash
pip install -r requirements.txt
```

4. **Configure environment**:
```bash
copy .env.example .env
# Edit .env with your actual API keys and settings
```

5. **Create database**:
```bash
python -c "from src.database.database import create_all_tables; create_all_tables()"
```

6. **Run application**:
```bash
python main.py
# Or with Uvicorn (recommended for development; reload will restart on code changes):
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend & backend simultaneously

The UI lives under `static/` and is served by the same FastAPI process. Open `http://localhost:8000/` in your browser after starting the server. The frontend issues API calls to `
/api/...` endpoints – if the backend process stops, the page will display error notifications and no data will load (this is expected behaviour). To keep the UI responsive you must keep the backend running in another terminal; you can also serve the frontend separately with a simple HTTP server if you prefer, e.g.: 

```bash
# optional: serve static assets independently while backend runs
cd static
python -m http.server 3000
# open http://localhost:3000/ and set API_BASE appropriately in app.js
```


### Common issues

- **Scheduler failed to start: No module named 'matplotlib'**
  This occurs during startup when the `ReportingService` module is imported but
  matplotlib is not installed. The scheduler now lazy‑imports reporting and
  the charting dependency is optional; just make sure your virtual
  environment has `matplotlib` (included in `requirements.txt`) or remove
  that line if you never generate charts.
  ```
  pip install -r requirements.txt
  ```

- **Frontend feels slow or unresponsive**
  Most delays on the UI are due to waiting on API responses. When the backend
  process is stopped or busy (e.g. running long prediction jobs), the browser
  will queue network requests which may appear to "hang."  You can make the
  frontend more resilient by:
    * Keeping the backend running continuously while you browse.
    * Enabling caching headers or using a service worker for static content.
    * Paging or limiting results in the API (the current implementation returns
      all rows, which may be slow if you have thousands of monitors).

  If you want to develop the frontend independently, host it on a separate port
  and update the `API_BASE` variable in `static/js/app.js` to point at the
  backend.  This also allows you to run an HTTP server with live reload tools
  (webpack, parcel, etc.) while the backend runs in another terminal.


### Docker Setup

1. **Build and run with Docker Compose**:
```bash
docker-compose up -d
```

2. **Access the application**:
- API: http://localhost:8000
- API Docs: http://localhost:8000/docs
- Redoc: http://localhost:8000/redoc

## Configuration

### Environment Variables

Key environment variables in `.env`:

```
# Azure OpenAI
AZURE_OPENAI_API_KEY=your_key
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT=gpt-4

# Site24x7 API
SITE24X7_API_KEY=your_key

# Database
DATABASE_URL=postgresql://user:password@localhost:5432/outage_prediction

# Monitoring
MONITORING_INTERVAL_SECONDS=300  # 5 minutes
PREDICTION_WINDOW_HOURS=24       # Predict 24 hours ahead
MIN_CONFIDENCE_THRESHOLD=0.7      # 70% minimum confidence

# Reports
REPORT_GENERATION_HOUR=9          # 9 AM daily
REPORT_FORMAT=pdf                 # pdf, html, json
```

## API Endpoints

### Monitors
- `GET /api/monitors/` - List all monitors
- `GET /api/monitors/{id}` - Get monitor details
- `GET /api/monitors/{id}/metrics` - Get metrics for monitor
- `GET /api/monitors/{id}/status` - Get current status
- `POST /api/monitors/sync` - Sync from Site24x7
- `POST /api/monitors/{id}/collect-metrics` - Manually collect metrics

### Predictions
- `GET /api/predictions/` - List predictions
- `GET /api/predictions/{id}` - Get prediction details
- `POST /api/predictions/predict/{monitor_id}` - Predict outage
- `POST /api/predictions/predict-all` - Predict for all monitors
- `GET /api/predictions/accuracy/overall` - Get accuracy metrics

### Reports
- `GET /api/reports/` - List reports
- `GET /api/reports/{id}` - Get report details
- `GET /api/reports/{id}/view` - **View HTML report** (shown in UI modal or browser)
- `GET /api/reports/{id}/download` - **Download report** (supports `?format=pdf` conversion)
- `POST /api/reports/generate-daily` - Generate daily report
- `GET /api/reports/statistics/current` - Get current statistics
- `GET /api/reports/accuracy/metrics` - Get accuracy metrics

### Dashboard and Frontend
The root path `/` now redirects to `/dashboard` so the single-page UI is served directly. The dashboard JavaScript fetches status from `/api/status` to avoid JSON parsing issues when the root page is returned.

### Monitor Details
A new endpoint `/api/monitors/{id}/detailed-metrics` returns extended metrics, recent predictions, an AI-generated explanation with reasoning, and recommended actions. This powers the "View" button on the monitors tab.

## Background Tasks

The system automatically runs these scheduled tasks:

| Task | Frequency | Description |
|------|-----------|-------------|
| Metric Collection | Every 5 minutes | Collects performance metrics from monitors |
| Outage Detection | Every 1 minute | Detects and records active outages |
| Predictions | Every 1 hour | Runs ML predictions for all monitors |
| Monitor Sync | Every 6 hours | Syncs monitors from Site24x7 |
| Report Generation | Daily at 9 AM | Generates daily comprehensive report |

## Database Schema

### Key Tables

- **monitors**: Services being monitored
- **metric_readings**: Performance metrics over time
- **outages**: Historical outage records
- **outage_predictions**: ML-based predictions
- **reports**: Generated reports
- **alerts**: Alert history

## ML Model

### Features Used

The prediction model uses 8 key features:
1. Average response time
2. Average availability percentage
3. Error rate
4. Response time trend
5. Response time volatility
6. CPU usage
7. Memory usage
8. Disk usage

### Model Training

The system uses RandomForestClassifier with:
- 100 estimators
- Max depth of 10
- Trained on historical data

### Azure OpenAI Integration

GPT-4 analyzes predictions to identify:
- Warning signs
- Root causes
- Preventive actions

## Usage Examples

### Sync Monitors from Site24x7

```bash
curl -X POST http://localhost:8000/api/monitors/sync
```

### Predict Outages for All Monitors

```bash
curl -X POST http://localhost:8000/api/predictions/predict-all
```

### Get Recent Predictions

```bash
curl http://localhost:8000/api/predictions?hours=24&limit=10
```

### Generate Daily Report

```bash
curl -X POST http://localhost:8000/api/reports/generate-daily
```

### Get Current Statistics

```bash
curl http://localhost:8000/api/reports/statistics/current?days=30
```

## Performance Metrics

The system tracks:
- **Uptime/Availability** - Percentage of time services are available
- **Response Time** - Average and P95 response times
- **Error Rate** - Failed check percentage
- **SLA Compliance** - Adherence to service level agreements
- **Prediction Accuracy** - Accuracy of outage predictions

## Alerts

Configure alerts through:
- **Email**: SMTP-based email notifications
- **Slack**: Webhook integration for Slack channels
- **Webhooks**: Custom HTTP webhooks for integration with other systems

## Logging

All operations are logged to:
- Console output
- `logs/app.log` file

Log levels:
- INFO: Normal operations
- WARNING: Outages and alerts
- ERROR: System errors
- DEBUG: Detailed debugging (when DEBUG=true)

## Testing

Run tests:

```bash
pytest tests/ -v
```

## Monitoring the Application

### Health Check
```bash
curl http://localhost:8000/health
```

### API Status
```bash
curl http://localhost:8000/api/status
```

### View Logs (Docker)
```bash
docker-compose logs -f app
```

## Troubleshooting

### Database Connection Error
- Ensure PostgreSQL is running
- Check DATABASE_URL in .env

### Azure OpenAI Not Working
- Verify AZURE_OPENAI_API_KEY and AZURE_OPENAI_ENDPOINT
- Check internet connectivity

### Site24x7 Sync Failing
- Verify SITE24X7_API_KEY is correct
- Check Site24x7 API status

### Predictions Not Running
- Check scheduler logs
- Verify metrics are being collected
- Check minimum confidence threshold setting

## Performance Optimization

- Use PostgreSQL connection pooling
- Enable Redis caching for frequently accessed data
- Run multiple uvicorn workers
- Implement database query indexing

## Security Considerations

- Use environment variables for all secrets
- Enable HTTPS in production
- Implement API authentication/authorization
- Regularly update dependencies
- Use network firewalls
- Enable audit logging

## Deployment

### Cloud Deployment (Azure)

1. Create Azure Container Registry
2. Build and push Docker image
3. Deploy to Azure Container Instances or Kubernetes
4. Configure managed database (Azure Database for PostgreSQL)
5. Set environment variables in Azure Key Vault

### Kubernetes Deployment

See `k8s/` directory for Kubernetes manifests (create if needed)

## Contributing

1. Fork the repository
2. Create feature branch
3. Make changes and test
4. Submit pull request

## License

MIT License - See LICENSE file for details

## Support

For issues, questions, or suggestions:
- Create an issue on GitHub
- Contact: support@example.com

## Roadmap

- [ ] Machine learning model improvements
- [ ] Advanced anomaly detection
- [ ] Real-time dashboards (WebSocket support)
- [ ] Mobile app
- [ ] Multi-tenant support
- [ ] Custom alert templates
- [ ] Advanced analytics and insights
- [ ] Integration with more monitoring platforms

## Credits

Built with:
- **FastAPI**: Modern Python web framework
- **SQLAlchemy**: Python ORM
- **PostgreSQL**: Reliable relational database
- **Azure OpenAI**: Advanced AI capabilities
- **scikit-learn**: Machine learning
- **APScheduler**: Task scheduling

---

**Version**: 1.0.0  
**Last Updated**: March 2026
