"""进场单领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class EntryService(BaseModuleService):
    MODULE = "entry"
    ENTITY = "进场单"
    OPERATION_TERM = "核验进场"
    ACTION_HOLD = None
    LIST_FIELDS = ["进场单号", "展位编号", "施工人员", "进场时间", "携带工具", "核验人", "备注"]
    REQUIRED_FIELDS = ["进场单号", "展位编号", "施工人员"]
    STATUS_ORDER = ["待核验", "已进场", "已离场", "已拒绝"]
    ACTION_RULES = {"核验进场": "已进场", "登记离场": "已离场", "拒绝进场": "已拒绝"}
    NEGATIVE_ACTIONS = ["拒绝进场"]
