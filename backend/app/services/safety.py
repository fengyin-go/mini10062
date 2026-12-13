"""安全检查领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class SafetyService(BaseModuleService):
    MODULE = "safety"
    ENTITY = "安全检查"
    OPERATION_TERM = "登记通过"
    ACTION_HOLD = None
    LIST_FIELDS = ["检查单号", "展位编号", "检查项", "检查结论", "检查人", "检查时间", "备注"]
    REQUIRED_FIELDS = ["检查单号", "展位编号", "检查项"]
    STATUS_ORDER = ["待检查", "已通过", "需整改", "已复检"]
    ACTION_RULES = {"登记通过": "已通过", "要求整改": "需整改", "完成复检": "已复检"}
    NEGATIVE_ACTIONS = []
