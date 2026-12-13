"""电路布线领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class WiringService(BaseModuleService):
    MODULE = "wiring"
    ENTITY = "布线单"
    OPERATION_TERM = "完成布线"
    ACTION_HOLD = None
    LIST_FIELDS = ["布线单号", "展位编号", "回路编号", "额定功率", "施工人", "验收结论", "备注"]
    REQUIRED_FIELDS = ["布线单号", "展位编号", "回路编号"]
    STATUS_ORDER = ["待施工", "已布线", "已验收", "已整改"]
    ACTION_RULES = {"完成布线": "已布线", "验收布线": "已验收", "要求整改": "已整改"}
    NEGATIVE_ACTIONS = []
