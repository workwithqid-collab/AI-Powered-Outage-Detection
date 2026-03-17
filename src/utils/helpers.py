"""
Utility functions
"""
import hashlib
import json
from datetime import datetime
from typing import Any, Dict


def hash_dict(data: Dict) -> str:
    """
    Create hash of a dictionary
    """
    json_str = json.dumps(data, sort_keys=True, default=str)
    return hashlib.sha256(json_str.encode()).hexdigest()


def safe_dict_get(data: Dict, key_path: str, default: Any = None) -> Any:
    """
    Safely get nested dictionary value
    key_path: "key1.key2.key3"
    """
    try:
        keys = key_path.split(".")
        value = data
        
        for key in keys:
            if isinstance(value, dict):
                value = value.get(key)
            else:
                return default
        
        return value if value is not None else default
    
    except Exception:
        return default


def format_duration(seconds: float) -> str:
    """
    Format seconds to human-readable duration
    """
    if seconds < 60:
        return f"{int(seconds)}s"
    elif seconds < 3600:
        minutes = seconds / 60
        return f"{minutes:.1f}m"
    elif seconds < 86400:
        hours = seconds / 3600
        return f"{hours:.1f}h"
    else:
        days = seconds / 86400
        return f"{days:.1f}d"


def get_percentage_change(old_value: float, new_value: float) -> float:
    """
    Calculate percentage change
    """
    if old_value == 0:
        return 0
    
    return ((new_value - old_value) / old_value) * 100


def calculate_sla_compliance(uptime_percent: float, target_sla: float = 99.9) -> Dict:
    """
    Calculate SLA compliance
    """
    return {
        "uptime_percent": round(uptime_percent, 2),
        "target_sla": target_sla,
        "is_compliant": uptime_percent >= target_sla,
        "difference": round(target_sla - uptime_percent, 2)
    }
