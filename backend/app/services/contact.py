"""应急联络领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ContactService(BaseModuleService):
    MODULE = "contact"
    ENTITY = "联络人"
    OPERATION_TERM = "确认在岗"
    ACTION_HOLD = None
    LIST_FIELDS = ["联络编号", "展会编号", "联络人", "岗位职责", "值班电话", "在岗状态", "备注"]
    REQUIRED_FIELDS = ["联络编号", "展会编号", "联络人"]
    STATUS_ORDER = ["待确认", "在岗", "离岗", "已替换"]
    ACTION_RULES = {"确认在岗": "在岗", "登记离岗": "离岗", "替换联络人": "已替换"}
    NEGATIVE_ACTIONS = []
