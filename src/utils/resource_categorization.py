"""
Helper functions for resource categorization and duplicate management
"""
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# Category mapping based on Azure resource types and patterns
CATEGORY_MAPPING = {
    # Virtual Machines
    'AZURE-VM': 'vm',
    'azure-vm': 'vm',
    'server': 'vm',
    'SERVER': 'vm',
    
    # SQL Servers and Databases
    'AZURE-SQLSERVER': 'sql_server',
    'AZURE-SQLDATABASE': 'sql_server',
    'AZURE-SQLDB': 'sql_server',
    'azure-sqlserver': 'sql_server',
    'azure-sqldatabase': 'sql_server',
    
    # App Services & Web
    'AZURE-SITES': 'app_service',
    'AZURE-APPSERVICE': 'app_service',
    'azure-sites': 'app_service',
    'website': 'app_service',
    'WEBSITE': 'app_service',
    
    # API Management & Gateways
    'AZURE-APIM': 'gateway',
    'AZURE-GATEWAY': 'gateway',
    'api': 'gateway',
    'gateway': 'gateway',
    
    # Storage
    'AZURE-STORAGEACCOUNT': 'storage',
    'AZURE-STORAGE': 'storage',
    'azure-storage': 'storage',
    
    # Cache Services
    'AZURE-REDIS': 'cache',
    'AZURE-CACHE': 'cache',
    'redis': 'cache',
    'cache': 'cache',
    
    # Load Balancers
    'AZURE-LB': 'load_balancer',
    'AZURE-LOADBALANCER': 'load_balancer',
    'loadbalancer': 'load_balancer',
    
    # Serverless
    'AZURE-FUNCTION': 'serverless',
    'AZURE-LOGICAPP': 'serverless',
    'function app': 'serverless',
    
    # CDN
    'AZURE-CDN': 'cdn',
    'AZURE-FRONTDOOR': 'cdn',
    'cdn': 'cdn',
    'front door': 'cdn',
    
    # Azure Service Bus
    'AZURE-SBQUEUE': 'other',
    'AZURE-SBQUEUE': 'other',
    'AZURE-SBNAMESPACE': 'other',
    'AZURE-SERVICEBUSTOPICS': 'other',
    
    # Azure Insights
    'AZURE-INSIGHTCOMPONENTS': 'other',
    'AZURE-INSIGHTS': 'other',
    
    # Network
    'AZURE-VNET': 'other',
    'AZURE-SUBNET': 'other',
    'AZURE-SERVERFARMS': 'other',
}

# Name patterns for categorization
NAME_PATTERNS = {
    'vm': ['vm', 'virtual machine', 'server', 'instance'],
    'sql_server': ['sql', 'database', 'db', 'sqldb', 'sqldatabase'],
    'app_service': ['app', 'service', 'web', 'website', 'api', 'function'],
    'gateway': ['gateway', 'apim', 'api management'],
    'storage': ['storage', 'blob', 'container'],
    'cache': ['cache', 'redis'],
    'load_balancer': ['lb', 'load', 'balancer'],
    'serverless': ['function', 'logic', 'timer'],
    'cdn': ['cdn', 'front', 'door'],
}


def detect_resource_category(monitor_type: Optional[str], name: Optional[str]) -> str:
    """
    Auto-detect resource category based on monitor type and name
    
    Args:
        monitor_type: The Azure resource type (e.g., 'AZURE-VM', 'AZURE-SITES')
        name: The resource name
    
    Returns:
        Resource category string
    """
    
    # First, try to match by monitor_type
    if monitor_type:
        if monitor_type in CATEGORY_MAPPING:
            return CATEGORY_MAPPING[monitor_type]
        
        # Try case-insensitive match
        monitor_type_lower = monitor_type.lower()
        for key, value in CATEGORY_MAPPING.items():
            if key.lower() == monitor_type_lower:
                return value
    
    # Then, try to match by name patterns
    if name:
        name_lower = name.lower()
        for category, patterns in NAME_PATTERNS.items():
            for pattern in patterns:
                if pattern in name_lower:
                    return category
    
    # Default to 'other' if no match found
    return 'other'


def categorize_monitor(monitor_type: Optional[str], name: Optional[str]) -> str:
    """Alias for detect_resource_category"""
    return detect_resource_category(monitor_type, name)
