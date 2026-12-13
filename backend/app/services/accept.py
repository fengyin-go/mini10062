"""验收单领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class AcceptService(BaseModuleService):
    MODULE = "accept"
    ENTITY = "验收单"
    OPERATION_TERM = "通过验收"
    ACTION_HOLD = None
    LIST_FIELDS = ["验收单号", "展位编号", "验收项目", "验收结论", "验收人", "验收时间", "备注"]
    REQUIRED_FIELDS = ["验收单号", "展位编号", "验收项目"]
    STATUS_ORDER = ["待验收", "已通过", "需整改", "已复验"]
    ACTION_RULES = {"通过验收": "已通过", "要求整改": "需整改", "完成复验": "已复验"}
    NEGATIVE_ACTIONS = []
