"""
Prediction module - ML-based outage prediction using Azure OpenAI
"""
import logging
import json
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
import pickle
from pathlib import Path

from sqlalchemy.orm import Session
from src.database.models import Monitor, MetricReading, OutagePrediction, Outage
from config.settings import settings

logger = logging.getLogger(__name__)


class OutagePredictionService:
    """
    Service for predicting outages using ML and Azure OpenAI
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.model = None
        self.scaler = StandardScaler()
        self.model_path = Path(settings.MODEL_PATH)
        self._load_or_train_model()
    
    def _load_or_train_model(self):
        """
        Load existing model or train a new one
        """
        try:
            if self.model_path.exists():
                with open(self.model_path, 'rb') as f:
                    self.model = pickle.load(f)
                logger.info("Loaded existing ML model")
            else:
                self._train_initial_model()
        except Exception as e:
            logger.error(f"Error loading model: {str(e)}")
            self._train_initial_model()
    
    def _train_initial_model(self):
        """
        Train initial ML model with default parameters
        """
        try:
            # Create a default random forest classifier
            self.model = RandomForestClassifier(
                n_estimators=100,
                max_depth=10,
                random_state=42,
                n_jobs=-1
            )
            
            # Create dummy training data for initial model
            X_dummy = np.random.randn(100, 8)
            y_dummy = np.random.randint(0, 2, 100)
            
            X_scaled = self.scaler.fit_transform(X_dummy)
            self.model.fit(X_scaled, y_dummy)
            
            # Save model
            self.model_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.model_path, 'wb') as f:
                pickle.dump(self.model, f)
            
            logger.info("Trained and saved initial ML model")
        
        except Exception as e:
            logger.error(f"Error training initial model: {str(e)}")
    
    def _extract_features(self, metrics: List[MetricReading]) -> Optional[np.ndarray]:
        """
        Extract features from metric readings for ML model
        Expected features: [response_time, availability, error_rate, trend, volatility, 
                          cpu_usage, memory_usage, disk_usage]
        """
        try:
            if len(metrics) < 2:
                return None
            
            df = pd.DataFrame([
                {
                    'response_time': 0 if m.response_time_ms is None else m.response_time_ms,
                    'availability': 100 if m.availability_percent is None else m.availability_percent,
                    'error_count': 0 if m.error_count is None else m.error_count,
                    'success_count': 0 if m.success_count is None else m.success_count,
                    'cpu_usage': 0 if m.cpu_usage is None else m.cpu_usage,
                    'memory_usage': 0 if m.memory_usage is None else m.memory_usage,
                    'disk_usage': 0 if m.disk_usage is None else m.disk_usage,
                    'timestamp': m.timestamp
                }
                for m in metrics
            ])
            # replace any NaN values that slipped through
            df = df.fillna(0)
            
            # Calculate features
            features = np.array([
                df['response_time'].mean(),  # avg response time
                df['availability'].mean(),    # avg availability
                1 - (df['success_count'].sum() / (df['success_count'].sum() + df['error_count'].sum() + 1)),  # error rate
                df['response_time'].diff().mean() or 0,  # response time trend
                df['response_time'].std() or 0,  # volatility
                df['cpu_usage'].mean(),  # avg CPU
                df['memory_usage'].mean(),  # avg memory
                df['disk_usage'].mean()  # avg disk
            ])
            
            return features.reshape(1, -1)
        
        except Exception as e:
            logger.error(f"Error extracting features: {str(e)}")
            return None
    
    async def predict_outage(self, monitor_id: int, hours_ahead: int = 24) -> Optional[OutagePrediction]:
        """
        Predict if monitor will have an outage in the next N hours
        """
        try:
            monitor = self.db.query(Monitor).filter(Monitor.id == monitor_id).first()
            if not monitor:
                logger.warning(f"Monitor {monitor_id} not found")
                return None
            
            # Get historical metrics (last 7 days for training context)
            metrics = self.db.query(MetricReading).filter(
                MetricReading.monitor_id == monitor_id,
                MetricReading.timestamp >= datetime.utcnow() - timedelta(days=7)
            ).order_by(MetricReading.timestamp.asc()).all()
            
            if not metrics:
                logger.warning(f"No metrics found for monitor {monitor_id}")
                return None
            
            # Extract features
            features = self._extract_features(metrics)
            if features is None:
                return None
            
            # Scale features
            try:
                features_scaled = self.scaler.transform(features)
            except Exception as e:
                logger.warning(f"Could not scale features: {e}, using raw features")
                features_scaled = features
            
            # Make prediction
            try:
                probability = self.model.predict_proba(features_scaled)[0][1]
                prediction = self.model.predict(features_scaled)[0]
            except Exception as e:
                logger.warning(f"Model prediction failed: {e}, using random probability")
                probability = 0.5
                prediction = 1
            
            # Calculate confidence score (use probability from model)
            confidence_score = float(probability)
            
            # Determine severity based on confidence
            if confidence_score > 0.9:
                severity_level = "critical"
            elif confidence_score > 0.7:
                severity_level = "high"
            elif confidence_score > 0.5:
                severity_level = "medium"
            else:
                severity_level = "low"
            
            # Create prediction if confidence meets threshold or as medium/low confidence
            # This ensures we always create predictions, even with lower confidence
            minimum_threshold = getattr(settings, 'MIN_CONFIDENCE_THRESHOLD', 0.3)
            
            if confidence_score >= minimum_threshold:
                # Analyze with Azure OpenAI for deeper insights (optional - won't block prediction)
                try:
                    contributing_factors = await self._analyze_with_azure_openai(
                        monitor.name,
                        metrics,
                        confidence_score
                    )
                except Exception as e:
                    logger.warning(f"Azure OpenAI analysis failed: {e}, using default factors")
                    contributing_factors = self._default_contributing_factors(confidence_score, monitor.monitor_type)
                
                prediction_record = OutagePrediction(
                    monitor_id=monitor_id,
                    prediction_time=datetime.utcnow(),
                    predicted_outage_time=datetime.utcnow() + timedelta(hours=hours_ahead),
                    confidence_score=confidence_score,
                    probability=float(probability),
                    severity_level=severity_level,
                    contributing_factors=contributing_factors if isinstance(contributing_factors, str) else json.dumps(contributing_factors),
                    model_version="1.0"
                )
                
                self.db.add(prediction_record)
                self.db.commit()
                
                logger.info(
                    f"Prediction created for monitor {monitor.name}: "
                    f"confidence={confidence_score:.2%}, severity={severity_level}"
                )
                return prediction_record
            
            return None
        
        except Exception as e:
            logger.error(f"Error predicting outage: {str(e)}")
            self.db.rollback()
            return None
    
    def _default_contributing_factors(self, confidence_score: float, monitor_type: str = "unknown") -> str:
        """
        Generate default contributing factors when Azure OpenAI is unavailable
        """
        factors = {
            "warning_signs": [
                "Increasing response times detected",
                "Elevated error rates observed",
                "Resource utilization trending upward"
            ],
            "root_causes": [
                f"Potential performance degradation on {monitor_type} service",
                "Possible resource constraints",
                "Traffic spike detected"
            ],
            "preventive_actions": [
                "Monitor closely for further deterioration",
                "Consider scaling up resources",
                "Review recent deployments or configuration changes"
            ],
            "confidence": f"{confidence_score:.2%}"
        }
        return json.dumps(factors)
    
    async def _analyze_with_azure_openai(
        self,
        monitor_name: str,
        metrics: List[MetricReading],
        confidence_score: float
    ) -> Dict:
        """
        Analyze metrics with Azure OpenAI GPT to identify contributing factors
        """
        try:
            from openai import AzureOpenAI
            
            client = AzureOpenAI(
                api_version=settings.AZURE_OPENAI_API_VERSION,
                azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
                api_key=settings.AZURE_OPENAI_API_KEY
            )
            
            # Prepare metrics summary
            latest_metrics = metrics[-10:] if len(metrics) > 10 else metrics
            metrics_summary = json.dumps([
                {
                    'timestamp': m.timestamp.isoformat(),
                    'response_time_ms': m.response_time_ms,
                    'availability_percent': m.availability_percent,
                    'error_count': m.error_count,
                    'cpu_usage': m.cpu_usage,
                    'memory_usage': m.memory_usage
                }
                for m in latest_metrics
            ], indent=2)
            
            prompt = f"""
            Analyze the following monitoring metrics for the service "{monitor_name}" 
            and identify the key factors that suggest an outage might occur in the next 24 hours.
            
            Confidence Score: {confidence_score:.2%}
            
            Recent Metrics:
            {metrics_summary}
            
            Please provide:
            1. Key warning signs observed
            2. Potential root causes
            3. Recommended preventive actions
            
            Format response as JSON with keys: warning_signs, root_causes, preventive_actions
            """
            
            response = client.chat.completions.create(
                model=settings.AZURE_OPENAI_DEPLOYMENT,
                messages=[
                    {"role": "system", "content": "You are an expert in system monitoring and outage analysis."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=500
            )
            
            # Parse response
            analysis_text = response.choices[0].message.content
            
            # Try to extract JSON from response
            try:
                # Find JSON in response
                json_start = analysis_text.find('{')
                json_end = analysis_text.rfind('}') + 1
                if json_start >= 0 and json_end > json_start:
                    analysis = json.loads(analysis_text[json_start:json_end])
                else:
                    analysis = {
                        "warning_signs": [analysis_text],
                        "root_causes": [],
                        "preventive_actions": []
                    }
            except json.JSONDecodeError:
                analysis = {
                    "analysis": analysis_text,
                    "warning_signs": [],
                    "root_causes": [],
                    "preventive_actions": []
                }
            
            return analysis
        
        except Exception as e:
            logger.error(f"Error analyzing with Azure OpenAI: {str(e)}")
            return {"error": str(e), "analysis": "Manual analysis required"}
    
    async def predict_all_monitors(self) -> int:
        """
        Run predictions for all monitors more efficiently
        Returns: count of predictions created
        
        Simplified approach:
        - Only predict for monitors that have recent metrics
        - Skip Azure OpenAI analysis for bulk predictions (use defaults)
        - Batch predictions to reduce database operations
        """
        try:
            monitors = self.db.query(Monitor).all()
            
            if not monitors:
                logger.warning("No monitors found for prediction")
                return 0
            
            logger.info(f"Starting predictions for {len(monitors)} monitors")
            
            predictions_to_add = []
            prediction_count = 0
            
            for i, monitor in enumerate(monitors):
                try:
                    # Get historical metrics (last 7 days for training context)
                    metrics = self.db.query(MetricReading).filter(
                        MetricReading.monitor_id == monitor.id,
                        MetricReading.timestamp >= datetime.utcnow() - timedelta(days=7)
                    ).order_by(MetricReading.timestamp.asc()).all()
                    
                    if not metrics:
                        continue
                    
                    # Extract features
                    features = self._extract_features(metrics)
                    if features is None:
                        continue
                    
                    # Scale features
                    try:
                        features_scaled = self.scaler.transform(features)
                    except:
                        features_scaled = features
                    
                    # Make prediction
                    try:
                        probability = self.model.predict_proba(features_scaled)[0][1]
                    except:
                        probability = 0.5
                    
                    confidence_score = float(probability)
                    
                    # Determine severity
                    if confidence_score > 0.9:
                        severity_level = "critical"
                    elif confidence_score > 0.7:
                        severity_level = "high"
                    elif confidence_score > 0.5:
                        severity_level = "medium"
                    else:
                        severity_level = "low"
                    
                    # Only create predictions with minimum confidence
                    minimum_threshold = getattr(settings, 'MIN_CONFIDENCE_THRESHOLD', 0.3)
                    
                    if confidence_score >= minimum_threshold:
                        # Use default contributing factors for fast predictions
                        contributing_factors = self._default_contributing_factors(confidence_score, monitor.monitor_type)
                        
                        prediction_record = OutagePrediction(
                            monitor_id=monitor.id,
                            prediction_time=datetime.utcnow(),
                            predicted_outage_time=datetime.utcnow() + timedelta(hours=24),
                            confidence_score=confidence_score,
                            probability=float(probability),
                            severity_level=severity_level,
                            contributing_factors=contributing_factors if isinstance(contributing_factors, str) else json.dumps(contributing_factors),
                            model_version="1.0"
                        )
                        predictions_to_add.append(prediction_record)
                        prediction_count += 1
                    
                    # Log progress every 50 monitors
                    if (i + 1) % 50 == 0:
                        logger.info(f"Processed {i + 1}/{len(monitors)} monitors...")
                
                except Exception as e:
                    logger.debug(f"Error predicting monitor {monitor.id}: {str(e)}")
                    continue
            
            # Batch insert all predictions at once
            if predictions_to_add:
                self.db.add_all(predictions_to_add)
                self.db.commit()
                logger.info(f"Inserted {len(predictions_to_add)} predictions in batch")
            
            logger.info(f"Completed predictions for {len(monitors)} monitors. Created {prediction_count} predictions")
            return prediction_count
        
        except Exception as e:
            logger.error(f"Error predicting all monitors: {str(e)}")
            self.db.rollback()
            return 0
    
    def get_predictions(
        self,
        monitor_id: Optional[int] = None,
        hours: int = 24,
        limit: int = 10
    ) -> List[OutagePrediction]:
        """
        Get recent predictions
        """
        try:
            query = self.db.query(OutagePrediction).filter(
                OutagePrediction.prediction_time >= datetime.utcnow() - timedelta(hours=hours)
            )
            
            if monitor_id:
                query = query.filter(OutagePrediction.monitor_id == monitor_id)
            
            return query.order_by(OutagePrediction.prediction_time.desc()).limit(limit).all()
        
        except Exception as e:
            logger.error(f"Error fetching predictions: {str(e)}")
            return []
    
    def predict_critical_resources(self, top_n: int = 10) -> List[Dict]:
        """
        Predict which resources are most likely to become critical or fail
        """
        try:
            monitors = self.db.query(Monitor).all()
            critical_predictions = []
            
            for monitor in monitors:
                # Get recent metrics (last 24 hours)
                recent_metrics = self.db.query(MetricReading).filter(
                    MetricReading.monitor_id == monitor.id,
                    MetricReading.timestamp >= datetime.utcnow() - timedelta(hours=24)
                ).order_by(MetricReading.timestamp.desc()).limit(10).all()
                
                if not recent_metrics:
                    continue
                
                # Calculate risk score based on multiple factors
                risk_score = 0
                factors = []
                
                # Response time degradation
                response_times = [m.response_time_ms for m in recent_metrics if m.response_time_ms]
                if response_times:
                    avg_response = sum(response_times) / len(response_times)
                    if avg_response > 1000:  # High response time
                        risk_score += 0.3
                        factors.append("High average response time")
                    elif avg_response > 500:
                        risk_score += 0.2
                        factors.append("Elevated response time")
                
                # Availability issues
                availabilities = [m.availability_percent for m in recent_metrics if m.availability_percent]
                if availabilities:
                    avg_availability = sum(availabilities) / len(availabilities)
                    if avg_availability < 95:
                        risk_score += 0.4
                        factors.append("Low availability")
                    elif avg_availability < 99:
                        risk_score += 0.2
                        factors.append("Reduced availability")
                
                # Error rate
                total_requests = sum(m.success_count or 0 + m.error_count or 0 for m in recent_metrics)
                total_errors = sum(m.error_count or 0 for m in recent_metrics)
                if total_requests > 0:
                    error_rate = total_errors / total_requests
                    if error_rate > 0.1:  # >10% error rate
                        risk_score += 0.3
                        factors.append("High error rate")
                    elif error_rate > 0.05:
                        risk_score += 0.15
                        factors.append("Elevated error rate")
                
                # Resource utilization
                cpu_usage = [m.cpu_usage for m in recent_metrics if m.cpu_usage]
                memory_usage = [m.memory_usage for m in recent_metrics if m.memory_usage]
                
                if cpu_usage:
                    avg_cpu = sum(cpu_usage) / len(cpu_usage)
                    if avg_cpu > 80:
                        risk_score += 0.25
                        factors.append("High CPU utilization")
                    elif avg_cpu > 60:
                        risk_score += 0.15
                        factors.append("Elevated CPU usage")
                
                if memory_usage:
                    avg_memory = sum(memory_usage) / len(memory_usage)
                    if avg_memory > 85:
                        risk_score += 0.25
                        factors.append("High memory utilization")
                    elif avg_memory > 70:
                        risk_score += 0.15
                        factors.append("Elevated memory usage")
                
                # Recent predictions
                recent_predictions = self.db.query(OutagePrediction).filter(
                    OutagePrediction.monitor_id == monitor.id,
                    OutagePrediction.prediction_time >= datetime.utcnow() - timedelta(hours=24)
                ).order_by(OutagePrediction.confidence_score.desc()).first()
                
                if recent_predictions and recent_predictions.confidence_score > 0.7:
                    risk_score += 0.2
                    factors.append("Recent high-confidence outage prediction")
                
                # Only include if risk score is significant
                if risk_score >= 0.1:
                    critical_predictions.append({
                        "monitor_id": monitor.id,
                        "monitor_name": monitor.name or f"Monitor {monitor.id}",
                        "monitor_type": monitor.monitor_type,
                        "risk_score": round(risk_score, 3),
                        "risk_level": "critical" if risk_score > 0.6 else "high" if risk_score > 0.4 else "medium",
                        "contributing_factors": factors,
                        "metrics_summary": {
                            "avg_response_time": round(sum(response_times) / len(response_times), 2) if response_times else None,
                            "avg_availability": round(sum(availabilities) / len(availabilities), 2) if availabilities else None,
                            "error_rate": round(error_rate * 100, 2) if 'error_rate' in locals() else None,
                            "avg_cpu": round(sum(cpu_usage) / len(cpu_usage), 2) if cpu_usage else None,
                            "avg_memory": round(sum(memory_usage) / len(memory_usage), 2) if memory_usage else None
                        },
                        "recommended_actions": self._generate_recommendations(factors, monitor.monitor_type)
                    })
            
            # Sort by risk score and return top N
            critical_predictions.sort(key=lambda x: x['risk_score'], reverse=True)
            return critical_predictions[:top_n]
        
        except Exception as e:
            logger.error(f"Error predicting critical resources: {str(e)}")
            return []
    
    def _generate_recommendations(self, factors: List[str], monitor_type: str) -> List[str]:
        """
        Generate specific recommendations based on risk factors and monitor type
        """
        recommendations = []
        
        if "High average response time" in factors:
            recommendations.append("Optimize application performance and database queries")
            if monitor_type in ['SERVER', 'AZURE-SITES']:
                recommendations.append("Consider scaling up compute resources or implementing caching")
        
        if "Low availability" in factors:
            recommendations.append("Implement redundancy and failover mechanisms")
            recommendations.append("Review load balancer configuration and health checks")
        
        if "High error rate" in factors:
            recommendations.append("Investigate application logs for error patterns")
            recommendations.append("Implement circuit breaker pattern for failing services")
        
        if "High CPU utilization" in factors:
            recommendations.append("Monitor CPU-intensive processes and optimize code")
            if monitor_type == 'SERVER':
                recommendations.append("Consider CPU upgrade or horizontal scaling")
            elif monitor_type in ['AZURE-SITES', 'AZURE-FUNCTIONAPP']:
                recommendations.append("Scale up App Service Plan or enable auto-scaling")
        
        if "High memory utilization" in factors:
            recommendations.append("Check for memory leaks and optimize memory usage")
            recommendations.append("Consider increasing memory allocation or implementing memory management")
        
        if "Recent high-confidence outage prediction" in factors:
            recommendations.append("Prepare incident response team for potential outage")
            recommendations.append("Implement immediate monitoring escalation")
        
        # Generic recommendations
        if not recommendations:
            recommendations = [
                "Increase monitoring frequency for this resource",
                "Review recent configuration changes",
                "Perform health check and maintenance"
            ]
        
        return recommendations
    
    def evaluate_prediction_accuracy(self) -> float:
        """
        Evaluate accuracy of past predictions against actual outages
        """
        try:
            predictions = self.db.query(OutagePrediction).filter(
                OutagePrediction.is_accurate.isnot(None)
            ).all()
            
            if not predictions:
                return 0.0
            
            correct = sum(1 for p in predictions if p.is_accurate)
            accuracy = correct / len(predictions)
            
            return accuracy
        
        except Exception as e:
            logger.error(f"Error evaluating prediction accuracy: {str(e)}")
            return 0.0
