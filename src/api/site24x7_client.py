"""
Site24x7 API Client
Integrates with Site24x7 monitoring API to fetch monitoring data
"""
import aiohttp
import json
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from config.settings import settings
import logging

logger = logging.getLogger(__name__)


class Site24x7Client:
    """
    Client for interacting with Site24x7 API v3 using OAuth2
    """

    def __init__(self):
        self.client_id = settings.SITE24X7_CLIENT_ID
        self.client_secret = settings.SITE24X7_CLIENT_SECRET
        self.org_id = settings.SITE24X7_ORG_ID
        self.refresh_token = settings.SITE24X7_REFRESH_TOKEN
        self.base_url = "https://www.site24x7.com/api"
        self.timeout = aiohttp.ClientTimeout(total=30)
        self._access_token = None
        self._token_expires_at = None

        if not all([self.client_id, self.client_secret, self.refresh_token]):
            logger.warning("Site24x7 OAuth2 credentials not configured")

    async def _get_access_token(self) -> Optional[str]:
        """
        Get or refresh access token using refresh token
        """
        # Check if we have a valid token
        if self._access_token and self._token_expires_at:
            if datetime.utcnow() < self._token_expires_at:
                return self._access_token

        try:
            # Request new access token
            token_url = "https://accounts.zoho.com/oauth/v2/token"

            data = {
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "refresh_token": self.refresh_token,
                "grant_type": "refresh_token"
            }

            async with aiohttp.ClientSession(timeout=self.timeout) as session:
                async with session.post(token_url, data=data) as response:
                    if response.status == 200:
                        token_data = await response.json()
                        self._access_token = token_data.get("access_token")

                        # Set expiration (tokens typically last 1 hour)
                        expires_in = token_data.get("expires_in", 3600)
                        self._token_expires_at = datetime.utcnow() + timedelta(seconds=expires_in - 60)  # 1 min buffer

                        logger.info("Successfully refreshed Site24x7 access token")
                        return self._access_token
                    else:
                        logger.error(f"Failed to get access token: {response.status} - {await response.text()}")
                        return None

        except Exception as e:
            logger.error(f"Error getting access token: {str(e)}")
            return None

    async def _make_request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict] = None,
        data: Optional[Dict] = None
    ) -> Dict:
        """
        Make HTTP request to Site24x7 API with OAuth2 authentication
        """
        access_token = await self._get_access_token()
        if not access_token:
            return {"error": "Failed to obtain access token"}

        headers = {
            "Authorization": f"Zoho-oauthtoken {access_token}",
            "Content-Type": "application/json"
        }

        # Add organization ID if provided
        if self.org_id:
            headers["X-Zoho-Org-Id"] = str(self.org_id)

        url = f"{self.base_url}/{endpoint}"

        async with aiohttp.ClientSession(timeout=self.timeout) as session:
            async with session.request(
                method,
                url,
                headers=headers,
                params=params,
                json=data
            ) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    logger.error(f"API Error: {response.status} - {await response.text()}")
                    return {"error": f"HTTP {response.status}"}

    async def get_monitors(self) -> List[Dict]:
        """
        Get all monitors from Site24x7
        """
        try:
            response = await self._make_request("GET", "monitors")
            return response.get("data", [])
        except Exception as e:
            logger.error(f"Error fetching monitors: {str(e)}")
            return []

    async def get_monitor_details(self, monitor_id: str) -> Dict:
        """
        Get detailed information about a specific monitor
        """
        try:
            response = await self._make_request("GET", f"monitors/{monitor_id}")
            return response.get("data", {})
        except Exception as e:
            logger.error(f"Error fetching monitor details: {str(e)}")
            return {}

    async def get_monitor_metrics(
        self,
        monitor_id: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> Dict:
        """
        Get metrics/report for a monitor.
        Endpoint: GET /reports/{monitor_id}
        """
        if not start_time:
            start_time = datetime.utcnow() - timedelta(hours=24)
        if not end_time:
            end_time = datetime.utcnow()

        params = {
            "period": "pastdays",
            "number_of_days": "1"
        }

        try:
            # Try the correct endpoint for reports
            response = await self._make_request(
                "GET",
                f"reports/{monitor_id}",
                params=params
            )
            return response.get("data", {})
        except Exception as e:
            logger.error(f"Error fetching monitor metrics: {str(e)}")
            return {}

    async def get_monitor_status(self, monitor_id: str) -> Dict:
        """
        Get current status of a monitor.
        Note: Site24x7 API v3 includes status in the main monitor details endpoint
        """
        try:
            # Site24x7 doesn't have a separate /status endpoint
            # Status info is in the monitor details
            response = await self._make_request("GET", f"monitors/{monitor_id}")
            data = response.get("data", {})
            return data
        except Exception as e:
            logger.error(f"Error fetching monitor status: {str(e)}")
            return {}

    async def get_incidents(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        monitor_id: Optional[str] = None
    ) -> List[Dict]:
        """
        Get incidents/outages from Site24x7
        """
        if not start_time:
            start_time = datetime.utcnow() - timedelta(days=30)
        if not end_time:
            end_time = datetime.utcnow()

        params = {
            "start_date": int(start_time.timestamp()),
            "end_date": int(end_time.timestamp()),
        }

        if monitor_id:
            params["monitor_id"] = monitor_id

        try:
            response = await self._make_request("GET", "incidents", params=params)
            return response.get("data", [])
        except Exception as e:
            logger.error(f"Error fetching incidents: {str(e)}")
            return []

    async def get_uptime_percentage(self, monitor_id: str, days: int = 30) -> float:
        """
        Get uptime percentage for a monitor over the specified period
        """
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(days=days)

        try:
            response = await self._make_request(
                "GET",
                f"monitors/{monitor_id}/uptime",
                params={
                    "start_date": int(start_time.timestamp()),
                    "end_date": int(end_time.timestamp())
                }
            )
            return float(response.get("data", {}).get("uptime_percentage", 0))
        except Exception as e:
            logger.error(f"Error fetching uptime percentage: {str(e)}")
            return 0.0


# Create global client instance
site24x7_client = Site24x7Client()
