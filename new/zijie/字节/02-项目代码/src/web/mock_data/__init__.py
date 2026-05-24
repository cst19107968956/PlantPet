"""
Mock数据包
提供5种状态的完整Mock数据，用于前端独立开发和离线演示
Agent C 完善版本：统一导出接口
"""

from .healthy import MOCK_RESPONSE as HEALTHY_RESPONSE, MOCK_DIAGNOSIS as HEALTHY_DIAGNOSIS
from .mild import MOCK_RESPONSE as MILD_RESPONSE, MOCK_DIAGNOSIS as MILD_DIAGNOSIS
from .moderate import MOCK_RESPONSE as MODERATE_RESPONSE, MOCK_DIAGNOSIS as MODERATE_DIAGNOSIS
from .severe import MOCK_RESPONSE as SEVERE_RESPONSE, MOCK_DIAGNOSIS as SEVERE_DIAGNOSIS
from .critical import MOCK_RESPONSE as CRITICAL_RESPONSE, MOCK_DIAGNOSIS as CRITICAL_DIAGNOSIS

# 统一映射表
MOCK_DATA_MAP = {
    'healthy': (HEALTHY_RESPONSE, HEALTHY_DIAGNOSIS),
    'mild': (MILD_RESPONSE, MILD_DIAGNOSIS),
    'moderate': (MODERATE_RESPONSE, MODERATE_DIAGNOSIS),
    'severe': (SEVERE_RESPONSE, SEVERE_DIAGNOSIS),
    'critical': (CRITICAL_RESPONSE, CRITICAL_DIAGNOSIS),
}


def get_mock_data(severity: str):
    """
    获取指定严重程度的Mock数据

    Args:
        severity: healthy | mild | moderate | severe | critical

    Returns:
        (analyze_response, diagnose_response)
    """
    return MOCK_DATA_MAP.get(severity, (MODERATE_RESPONSE, MODERATE_DIAGNOSIS))
