"""证件发放领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class BadgeService(BaseModuleService):
    MODULE = "badge"
    ENTITY = "证件"
    OPERATION_TERM = "发放证件"
    ACTION_HOLD = None
    LIST_FIELDS = ["证件编号", "展会编号", "持证人", "证件类型", "有效期限", "发放人", "备注"]
    REQUIRED_FIELDS = ["证件编号", "展会编号", "持证人"]
    STATUS_ORDER = ["待制作", "已发放", "已回收", "已作废"]
    ACTION_RULES = {"发放证件": "已发放", "回收证件": "已回收", "作废证件": "已作废"}
    NEGATIVE_ACTIONS = ["作废证件"]
