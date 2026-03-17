"""
Reporting module - Generates reports on monitoring and prediction results
"""
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from io import BytesIO
import json
import base64
# plotting libraries are optional; if they're not installed, the
# reporting code will still work (charts simply won't be generated).
# This keeps the application starter light and avoids import errors when
# only backend logic is required (e.g. for unit tests or minimal builds).
try:
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
except ImportError:
    plt = None
    mdates = None
    logging.getLogger(__name__).warning("matplotlib not available; chart generation disabled")

# Azure OpenAI imports are optional; avoid import errors on systems
# where the package is not installed.  We'll lazily check availability.
try:
    from azure.identity import DefaultAzureCredential
    from azure.ai.openai import AzureOpenAI
except ImportError:
    DefaultAzureCredential = None
    AzureOpenAI = None
    logging.getLogger(__name__).warning("azure.ai SDK not available; AI features disabled")

from sqlalchemy.orm import Session
from src.database.models import Monitor, MetricReading, Outage, OutagePrediction, Report
from config.settings import settings

logger = logging.getLogger(__name__)


class ReportingService:
    """
    Service for generating monitoring and prediction reports
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.ai_client = None
        # only attempt to initialize if the SDK modules were successfully imported
        if AzureOpenAI and DefaultAzureCredential and settings.AZURE_OPENAI_API_KEY and settings.AZURE_OPENAI_ENDPOINT:
            try:
                credential = DefaultAzureCredential()
                self.ai_client = AzureOpenAI(
                    api_key=settings.AZURE_OPENAI_API_KEY,
                    azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
                    api_version=settings.AZURE_OPENAI_API_VERSION,
                    azure_deployment=settings.AZURE_OPENAI_DEPLOYMENT
                )
            except Exception as e:
                logger.warning(f"Failed to initialize AI client: {e}")
        else:
            if not AzureOpenAI or not DefaultAzureCredential:
                logger.debug("Azure OpenAI SDK not installed; skipping AI client initialization")
    
    def generate_ai_explanation(self, statistics: Dict, predictions: List[Dict]) -> str:
        """
        Generate AI-powered detailed explanation of the report
        """
        if not self.ai_client:
            # client wasn't initialized because either the SDK is missing or
            # the necessary settings (API key/endpoint) weren't provided.
            # Previously we returned a hard-coded message that appeared in
            # generated reports.  That caused confusion, so now we simply
            # omit the section when no AI is available.  The caller will
            # render nothing if the string is empty.
            logger.debug("AI client not configured; skipping analysis")
            return ""
        
        try:
            prompt = f"""
            Analyze the following system monitoring data and provide a detailed explanation:
            
            Statistics:
            - Total Monitors: {statistics.get('total_monitors', 0)}
            - Total Outages: {statistics.get('total_outages', 0)}
            - Total Downtime: {statistics.get('total_downtime_minutes', 0)} minutes
            - Average Response Time: {statistics.get('average_response_time_ms', 0):.2f} ms
            - Average Availability: {statistics.get('average_availability_percent', 0):.2f}%
            - SLA Compliance: {statistics.get('sla_compliance', 0):.2f}%
            
            Recent Predictions ({len(predictions)}):
            {json.dumps(predictions[:5], indent=2)}  # Show first 5 predictions
            
            Provide a comprehensive analysis including:
            1. Overall system health assessment
            2. Key findings and trends
            3. Potential root causes for any issues or alerts, including what error triggered them
            4. Explanation of why the error occurred and which resource(s) are affected
            5. Risk assessment for predicted outages
            6. Recommended actions and preventive measures, with clear next steps
            7. Specific resource recommendations or API references if additional investigation is needed
            
            Make the analysis detailed, explanatory and actionable – the reader should understand not only what happened but why and what to do next.
            """
            
            response = self.ai_client.chat.completions.create(
                model=settings.AZURE_OPENAI_DEPLOYMENT,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=2000,
                temperature=0.7
            )
            
            return response.choices[0].message.content
        
        except Exception as e:
            logger.error(f"Error generating AI explanation: {e}")
            # return empty string rather than exposing the exception text to the
            # API/UX; callers may still log this error if necessary.
            return "" 
    
    def generate_chart(self, data: Dict, chart_type: str = 'line') -> str:
        """
        Generate base64 encoded chart image
        """
        if plt is None or mdates is None:
            logger.warning("Chart libraries not available, skipping chart generation")
            return ""

        try:
            fig, ax = plt.subplots(figsize=(10, 6))
            
            if chart_type == 'availability_trend':
                # Sample availability trend chart
                dates = [datetime.now() - timedelta(days=i) for i in range(7)]
                availability = [99.5 + (i % 3) * 0.1 for i in range(7)]
                
                ax.plot(dates, availability, marker='o', linewidth=2, markersize=6)
                ax.set_title('System Availability Trend (Last 7 Days)')
                ax.set_ylabel('Availability (%)')
                ax.set_xlabel('Date')
                ax.grid(True, alpha=0.3)
                ax.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
                plt.setp(ax.xaxis.get_majorticklabels(), rotation=45)
            
            elif chart_type == 'response_time':
                # Response time distribution
                response_times = [50, 75, 100, 125, 150, 200]
                counts = [20, 35, 25, 15, 3, 2]
                
                ax.bar(response_times, counts, width=20, alpha=0.7, color='skyblue', edgecolor='navy')
                ax.set_title('Response Time Distribution')
                ax.set_xlabel('Response Time (ms)')
                ax.set_ylabel('Number of Requests')
                ax.grid(True, alpha=0.3)
            
            # Save to bytes buffer
            buf = BytesIO()
            fig.savefig(buf, format='png', dpi=100, bbox_inches='tight')
            buf.seek(0)
            image_base64 = base64.b64encode(buf.read()).decode('utf-8')
            plt.close(fig)
            
            return f"data:image/png;base64,{image_base64}"
        
        except Exception as e:
            logger.error(f"Error generating chart: {e}")
            return ""

    def convert_html_to_pdf(self, html: str) -> bytes:
        """
        Convert an HTML string to PDF bytes. Attempts multiple methods:
        1. WeasyPrint (best for CSS/base64 images support)
        2. xhtml2pdf (good HTML to PDF conversion)
        3. reportlab (fallback with styled text extraction)
        
        This ensures charts (base64 encoded) and styling are preserved in PDFs.
        """
        # Try WeasyPrint first (best results for base64 images and CSS)
        try:
            from weasyprint import HTML, CSS
            from io import BytesIO as BIO
            
            buf = BIO()
            HTML(string=html).write_pdf(buf)
            buf.seek(0)
            logger.info("PDF generated successfully with WeasyPrint")
            return buf.getvalue()
        except ImportError:
            logger.debug("WeasyPrint not available, trying xhtml2pdf")
        except Exception as e:
            logger.warning(f"WeasyPrint conversion failed: {e}, trying xhtml2pdf")
        
        # Try xhtml2pdf
        try:
            from xhtml2pdf import pisa
            
            buf = BytesIO()
            pisa_status = pisa.CreatePDF(html, dest=buf)
            if pisa_status.err:
                raise Exception("xhtml2pdf reported errors")
            buf.seek(0)
            logger.info("PDF generated successfully with xhtml2pdf")
            return buf.getvalue()
        except ImportError:
            logger.debug("xhtml2pdf not available, using reportlab fallback")
        except Exception as e:
            logger.warning(f"xhtml2pdf conversion failed: {e}, using reportlab fallback")
        
        # Fallback: Extract styled content using reportlab
        try:
            from reportlab.lib.pagesizes import letter, A4
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Image, Table, TableStyle
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from reportlab.lib import colors
            import re
            
            buf = BytesIO()
            doc = SimpleDocTemplate(buf, pagesize=letter, topMargin=0.5*inch, bottomMargin=0.5*inch)
            styles = getSampleStyleSheet()
            story = []
            
            # Create custom styles for better looking reports
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=24,
                textColor=colors.HexColor('#2c3e50'),
                spaceAfter=30,
                alignment=1  # Center alignment
            )
            
            heading_style = ParagraphStyle(
                'CustomHeading',
                parent=styles['Heading2'],
                fontSize=14,
                textColor=colors.HexColor('#34495e'),
                spaceAfter=12,
                spaceBefore=12
            )
            
            normal_style = ParagraphStyle(
                'CustomNormal',
                parent=styles['Normal'],
                fontSize=10,
                textColor=colors.HexColor('#2c3e50'),
                spaceAfter=8
            )
            
            # Extract from HTML
            # Remove script tags and style tags for cleaner extraction
            clean_html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
            clean_html = re.sub(r'<style[^>]*>.*?</style>', '', clean_html, flags=re.DOTALL | re.IGNORECASE)
            
            # Extract title
            title_match = re.search(r'<title>([^<]+)</title>', clean_html, re.IGNORECASE)
            if title_match:
                title_text = title_match.group(1)
                story.append(Paragraph(title_text, title_style))
                story.append(Spacer(1, 0.2*inch))
            
            # Extract headings and content
            # Split by heading tags to preserve structure
            sections = re.split(r'<h2[^>]*>([^<]+)</h2>', clean_html, flags=re.IGNORECASE)
            
            for i in range(1, len(sections), 2):
                if i < len(sections):
                    heading = sections[i].strip()
                    content = sections[i+1] if i+1 < len(sections) else ""
                    
                    # Add section heading
                    story.append(Paragraph(heading, heading_style))
                    
                    # Extract and add content
                    # Remove HTML tags but preserve structure
                    content_text = re.sub(r'<[^>]+>', ' ', content)
                    content_text = re.sub(r'\s+', ' ', content_text).strip()
                    
                    if content_text:
                        # Break long content into paragraphs
                        for line in content_text.split('.'):
                            line = line.strip()
                            if line:
                                story.append(Paragraph(line + '.', normal_style))
                    
                    story.append(Spacer(1, 0.1*inch))
                    
                    # Add page break if content is getting long
                    if len(story) > 20:
                        story.append(PageBreak())
            
            # Add footer
            story.append(Spacer(1, 0.2*inch))
            footer_style = ParagraphStyle(
                'Footer',
                parent=styles['Normal'],
                fontSize=8,
                textColor=colors.grey,
                alignment=1
            )
            story.append(Paragraph("AI-Powered Outage Prediction System Report", footer_style))
            story.append(Paragraph(f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}", footer_style))
            
            # Build PDF
            doc.build(story)
            buf.seek(0)
            logger.info("PDF generated successfully with reportlab fallback")
            return buf.getvalue()
            
        except Exception as e:
            logger.error(f"All PDF conversion methods failed: {e}")
            # Last resort: return HTML as text/plain (will be served as downloadable HTML)
            return html.encode('utf-8')
    
    def calculate_statistics(
        self,
        monitor_id: Optional[int] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict:
        """
        Calculate monitoring statistics
        """
        try:
            if not start_date:
                start_date = datetime.utcnow() - timedelta(days=30)
            if not end_date:
                end_date = datetime.utcnow()
            
            # Build base queries
            monitor_filter = Monitor.id == monitor_id if monitor_id else True
            
            # Get total monitors
            total_monitors = self.db.query(Monitor).filter(monitor_filter).count()
            
            # Get outages statistics in bulk
            outages_query = self.db.query(
                Outage.monitor_id,
                Outage.duration_minutes
            ).filter(
                Outage.start_time >= start_date,
                Outage.start_time <= end_date
            )
            
            if monitor_id:
                outages_query = outages_query.filter(Outage.monitor_id == monitor_id)
            
            outages_data = outages_query.all()
            total_outages = len(outages_data)
            total_downtime_minutes = sum(o.duration_minutes or 0 for o in outages_data)
            
            # Get metrics statistics in bulk
            metrics_query = self.db.query(
                MetricReading.response_time_ms,
                MetricReading.availability_percent
            ).filter(
                MetricReading.timestamp >= start_date,
                MetricReading.timestamp <= end_date
            )
            
            if monitor_id:
                metrics_query = metrics_query.filter(MetricReading.monitor_id == monitor_id)
            
            metrics_data = metrics_query.all()
            
            # Process metrics data
            response_times = []
            availabilities = []
            
            for response_time, availability in metrics_data:
                if response_time is not None and response_time == response_time:  # Check for NaN
                    response_times.append(response_time)
                if availability is not None and availability == availability:  # Check for NaN
                    availabilities.append(availability)
            
            # Calculate averages
            avg_response_time = sum(response_times) / len(response_times) if response_times else 0
            avg_availability = sum(availabilities) / len(availabilities) if availabilities else 100
            
            return {
                "period": {
                    "start_date": start_date.isoformat(),
                    "end_date": end_date.isoformat()
                },
                "total_monitors": total_monitors,
                "total_outages": total_outages,
                "total_downtime_minutes": round(total_downtime_minutes, 2),
                "average_response_time_ms": round(avg_response_time, 2),
                "average_availability_percent": round(avg_availability, 2),
                "sla_compliance": round(max(0, avg_availability - 0.5), 2)  # Simplified SLA
            }
        
        except Exception as e:
            logger.error(f"Error calculating statistics: {str(e)}")
            return {}
    
    def calculate_prediction_accuracy(self) -> Dict:
        """
        Calculate ML model prediction accuracy and performance metrics
        """
        try:
            # Get predictions with known outcomes
            predictions = self.db.query(OutagePrediction).filter(
                OutagePrediction.is_accurate.isnot(None)
            ).all()
            
            if not predictions:
                return {
                    "total_predictions": 0,
                    "accuracy": 0,
                    "message": "No evaluated predictions yet"
                }
            
            total_predictions = len(predictions)
            correct_predictions = sum(1 for p in predictions if p.is_accurate)
            false_positives = sum(1 for p in predictions if not p.is_accurate and p.confidence_score >= 0.7)
            true_positives = sum(1 for p in predictions if p.is_accurate and p.confidence_score >= 0.7)
            
            accuracy = (correct_predictions / total_predictions) * 100 if total_predictions > 0 else 0
            precision = (true_positives / (true_positives + false_positives)) * 100 if (true_positives + false_positives) > 0 else 0
            
            return {
                "total_predictions": total_predictions,
                "correct_predictions": correct_predictions,
                "false_positives": false_positives,
                "true_positives": true_positives,
                "accuracy_percent": round(accuracy, 2),
                "precision_percent": round(precision, 2)
            }
        
        except Exception as e:
            logger.error(f"Error calculating prediction accuracy: {str(e)}")
            return {}
    
    def generate_html_report(
        self,
        title: str,
        statistics: Dict,
        predictions: List[Dict],
        timezone: str = "UTC"
    ) -> str:
        """
        Generate HTML report with AI analysis and visuals
        """
        try:
            # Generate AI explanation
            ai_explanation = self.generate_ai_explanation(statistics, predictions)
            
            # Generate charts
            availability_chart = self.generate_chart({}, 'availability_trend')
            response_chart = self.generate_chart({}, 'response_time')
            
            html = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <title>{title}</title>
                <style>
                    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
                    body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 0; padding: 20px; background-color: #f5f5f5; }}
                    .container {{ max-width: 1200px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
                    h1 {{ color: #2c3e50; margin-bottom: 10px; font-size: 2.5em; page-break-after: avoid; }}
                    h2 {{ color: #34495e; margin-top: 40px; margin-bottom: 20px; border-bottom: 3px solid #3498db; padding-bottom: 10px; page-break-after: avoid; }}
                    h3 {{ color: #7f8c8d; margin-top: 30px; page-break-after: avoid; }}
                    .metric-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 20px; margin: 20px 0; }}
                    .metric-card {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; border-radius: 10px; text-align: center; box-shadow: 0 4px 6px rgba(0,0,0,0.1); page-break-inside: avoid; }}
                    .metric-value {{ font-size: 2em; font-weight: bold; margin: 10px 0; }}
                    .metric-label {{ font-size: 0.9em; opacity: 0.9; }}
                    .chart-container {{ background: white; padding: 20px; border-radius: 10px; margin: 20px 0; box-shadow: 0 2px 4px rgba(0,0,0,0.1); page-break-inside: avoid; }}
                    .chart {{ max-width: 100%; height: auto; border-radius: 5px; display: block; margin: 10px 0; }}
                    table {{ border-collapse: collapse; width: 100%; margin: 20px 0; background: white; border-radius: 8px; overflow: hidden; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
                    th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
                    th {{ background-color: #3498db; color: white; font-weight: 600; }}
                    tr:nth-child(even) {{ background-color: #f8f9fa; }}
                    tr:hover {{ background-color: #e3f2fd; }}
                    tr {{ page-break-inside: avoid; }}
                    .severity-critical {{ color: #e74c3c; font-weight: bold; }}
                    .severity-high {{ color: #e67e22; font-weight: bold; }}
                    .severity-medium {{ color: #f39c12; font-weight: bold; }}
                    .severity-low {{ color: #27ae60; font-weight: bold; }}
                    .ai-analysis {{ background: #ecf0f1; padding: 25px; border-radius: 10px; margin: 30px 0; border-left: 5px solid #3498db; page-break-inside: avoid; }}
                    .ai-analysis h3 {{ margin-top: 0; color: #2c3e50; }}
                    .recommendations {{ background: #d5f4e6; padding: 20px; border-radius: 10px; margin: 20px 0; border-left: 5px solid #27ae60; page-break-inside: avoid; }}
                    .recommendations ul {{ margin: 0; padding-left: 20px; }}
                    .recommendations li {{ margin: 8px 0; }}
                    .footer {{ margin-top: 50px; border-top: 1px solid #ddd; padding-top: 20px; font-size: 12px; color: #7f8c8d; text-align: center; page-break-after: avoid; }}
                    .alert-box {{ padding: 15px; border-radius: 5px; margin: 10px 0; page-break-inside: avoid; }}
                    .alert-critical {{ background-color: #fee; border-left: 4px solid #e74c3c; color: #721c24; }}
                    .alert-warning {{ background-color: #fff3cd; border-left: 4px solid #ffc107; color: #856404; }}
                    .alert-info {{ background-color: #d1ecf1; border-left: 4px solid #17a2b8; color: #0c5460; }}
                    
                    /* Print-friendly styling */
                    @media print {{
                        body {{ background: white; padding: 0; }}
                        .container {{ box-shadow: none; border-radius: 0; max-width: 100%; }}
                        .metric-card {{ page-break-inside: avoid; }}
                        .chart-container {{ page-break-inside: avoid; margin-bottom: 20px; }}
                        table {{ page-break-inside: avoid; }}
                        h1, h2, h3 {{ page-break-after: avoid; orphans: 3; widows: 3; }}
                        .ai-analysis, .recommendations, .alert-box {{ page-break-inside: avoid; }}
                        a {{ color: inherit; text-decoration: none; }}
                    }}
                </style>
            </head>
            <body>
                <div class="container">
                    <h1>{title}</h1>
                    <p style="color: #7f8c8d; font-size: 1.1em;">Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} {timezone}</p>
                    
                    <h2>📊 Key Metrics Overview</h2>
                    <div class="metric-grid">
                        <div class="metric-card">
                            <div class="metric-label">Total Monitors</div>
                            <div class="metric-value">{statistics.get('total_monitors', 0)}</div>
                        </div>
                        <div class="metric-card">
                            <div class="metric-label">Total Outages</div>
                            <div class="metric-value">{statistics.get('total_outages', 0)}</div>
                        </div>
                        <div class="metric-card">
                            <div class="metric-label">Downtime (minutes)</div>
                            <div class="metric-value">{statistics.get('total_downtime_minutes', 0)}</div>
                        </div>
                        <div class="metric-card">
                            <div class="metric-label">Avg Response Time</div>
                            <div class="metric-value">{statistics.get('average_response_time_ms', 0):.1f}ms</div>
                        </div>
                        <div class="metric-card">
                            <div class="metric-label">Availability</div>
                            <div class="metric-value">{statistics.get('average_availability_percent', 0):.1f}%</div>
                        </div>
                        <div class="metric-card">
                            <div class="metric-label">SLA Compliance</div>
                            <div class="metric-value">{statistics.get('sla_compliance', 0):.1f}%</div>
                        </div>
                    </div>
                    
                    <h2>📈 System Trends</h2>
                    <div class="chart-container">
                        <h3>Availability Trend (Last 7 Days)</h3>
                        {f'<img src="{availability_chart}" alt="Availability Chart" class="chart">' if availability_chart else '<p>Chart generation failed</p>'}
                    </div>
                    
                    <div class="chart-container">
                        <h3>Response Time Distribution</h3>
                        {f'<img src="{response_chart}" alt="Response Time Chart" class="chart">' if response_chart else '<p>Chart generation failed</p>'}
                    </div>
                    
                    <h2>🔮 AI-Powered Analysis</h2>
                    <div class="ai-analysis">
                        <h3>🤖 Intelligent System Analysis</h3>
                        <div style="line-height: 1.6;">
                            {ai_explanation.replace(chr(10), '<br>')}
                        </div>
                    </div>
                    
                    <h2>⚠️ Critical Predictions & Alerts</h2>
                    <table>
                        <tr>
                            <th>Monitor</th>
                            <th>Predicted Outage Time</th>
                            <th>Confidence</th>
                            <th>Severity</th>
                            <th>Contributing Factors</th>
                            <th>Recommended Actions</th>
                        </tr>
            """
            
            for pred in predictions:
                severity_class = f"severity-{pred.get('severity_level', 'medium').lower()}"
                factors = pred.get('contributing_factors', {})
                if isinstance(factors, str):
                    try:
                        factors = json.loads(factors)
                    except:
                        factors = {"error": "Could not parse factors"}
                
                warning_signs = factors.get('warning_signs', [])
                root_causes = factors.get('root_causes', [])
                preventive_actions = factors.get('preventive_actions', [])
                
                # Ensure all are strings for joining
                warning_signs = [str(ws) for ws in warning_signs] if isinstance(warning_signs, list) else []
                root_causes = [str(rc) for rc in root_causes] if isinstance(root_causes, list) else []
                preventive_actions = [str(pa) for pa in preventive_actions] if isinstance(preventive_actions, list) else []
                
                html += f"""
                        <tr>
                            <td><strong>{pred.get('monitor_name', 'Unknown')}</strong></td>
                            <td>{pred.get('predicted_outage_time', 'N/A')}</td>
                            <td><span class="{severity_class}">{pred.get('confidence_score', 0):.1%}</span></td>
                            <td><span class="{severity_class}">{pred.get('severity_level', 'Unknown').upper()}</span></td>
                            <td>
                                <div class="alert-box alert-warning">
                                    <strong>Warning Signs:</strong><br>
                                    {'<br>• '.join(warning_signs) if warning_signs else 'N/A'}
                                </div>
                                <div class="alert-box alert-critical">
                                    <strong>Root Causes:</strong><br>
                                    {'<br>• '.join(root_causes) if root_causes else 'N/A'}
                                </div>
                            </td>
                            <td>
                                <div class="recommendations">
                                    <ul>
                                        {' '.join(f'<li>{action}</li>' for action in preventive_actions) if preventive_actions else '<li>No specific actions available</li>'}
                                    </ul>
                                </div>
                            </td>
                        </tr>
                """
            
            html += """
                    </table>
                    
                    <h2>🎯 Actionable Recommendations</h2>
                    <div class="recommendations">
                        <h3>Immediate Actions Required:</h3>
                        <ul>
                            <li><strong>Monitor Priority:</strong> Focus on high-confidence predictions (>80%) for critical services</li>
                            <li><strong>Resource Optimization:</strong> Review CPU/memory usage patterns for predicted failures</li>
                            <li><strong>Incident Preparedness:</strong> Prepare response teams for predicted outage windows</li>
                            <li><strong>Capacity Planning:</strong> Scale resources for services showing consistent high utilization</li>
                            <li><strong>Monitoring Enhancement:</strong> Add detailed metrics collection for at-risk components</li>
                        </ul>
                        
                        <h3>Long-term Improvements:</h3>
                        <ul>
                            <li>Implement automated scaling based on prediction confidence scores</li>
                            <li>Enhance monitoring coverage for all critical system components</li>
                            <li>Develop predictive maintenance schedules using historical data</li>
                            <li>Establish service level agreements with clear escalation paths</li>
                            <li>Regular review and refinement of prediction models</li>
                        </ul>
                    </div>
                    
                    <div class="footer">
                        <p><strong>AI-Powered Outage Prediction System</strong></p>
                        <p>This comprehensive report includes intelligent analysis, visual trends, and actionable insights to help maintain system reliability and prevent outages.</p>
                        <p>Report ID: {datetime.utcnow().strftime('%Y%m%d_%H%M%S')}</p>
                    </div>
                </div>
            </body>
            </html>
            """
            
            return html
        
        except Exception as e:
            logger.error(f"Error generating HTML report: {str(e)}")
            return f"<html><body><h1>Error generating report</h1><p>{str(e)}</p></body></html>"
    
    def generate_json_report(
        self,
        title: str,
        statistics: Dict,
        predictions: List[Dict],
        accuracy_metrics: Dict
    ) -> str:
        """
        Generate JSON report
        """
        try:
            report = {
                "title": title,
                "timestamp": datetime.utcnow().isoformat(),
                "statistics": statistics,
                "predictions": predictions,
                "accuracy_metrics": accuracy_metrics
            }
            
            return json.dumps(report, indent=2)
        
        except Exception as e:
            logger.error(f"Error generating JSON report: {str(e)}")
            return ""
    
    def generate_daily_report(self) -> Optional[Report]:
        """
        Generate daily report
        """
        try:
            end_date = datetime.utcnow()
            start_date = end_date - timedelta(days=1)
            
            # Calculate statistics
            statistics = self.calculate_statistics(start_date=start_date, end_date=end_date)
            
            # Get predictions
            predictions_data = self.db.query(OutagePrediction).filter(
                OutagePrediction.prediction_time >= start_date,
                OutagePrediction.prediction_time <= end_date
            ).all()
            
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
            
            # Calculate accuracy
            accuracy_metrics = self.calculate_prediction_accuracy()
            
            # Generate HTML content
            html_content = self.generate_html_report(
                f"Daily Report - {end_date.date()}",
                statistics,
                predictions
            )
            
            # Create report record
            report = Report(
                report_type="daily",
                period_start=start_date,
                period_end=end_date,
                total_monitors=statistics.get("total_monitors", 0),
                total_outages=statistics.get("total_outages", 0),
                total_downtime_minutes=statistics.get("total_downtime_minutes", 0),
                average_response_time=statistics.get("average_response_time_ms", 0),
                availability_percent=statistics.get("average_availability_percent", 0),
                prediction_accuracy=accuracy_metrics.get("accuracy_percent", 0),
                content=html_content,
                format_type="html",
                recipients=[]
            )
            
            # Save report record
            self.db.add(report)
            logger.info(f"Generated daily report for {end_date.date()}")
            return report
        
        except Exception as e:
            logger.error(f"Error generating daily report: {str(e)}")
            # transaction context handles rollback automatically
            return None
    
    def get_reports(
        self,
        report_type: Optional[str] = None,
        limit: int = 10
    ) -> List[Report]:
        """
        Get reports
        """
        try:
            query = self.db.query(Report)
            
            if report_type:
                query = query.filter(Report.report_type == report_type)
            
            return query.order_by(Report.created_at.desc()).limit(limit).all()
        
        except Exception as e:
            logger.error(f"Error fetching reports: {str(e)}")
            return []
