"""变更单领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ChangeService(BaseModuleService):
    MODULE = "change"
    ENTITY = "变更单"
    OPERATION_TERM = "批准变更"
    ACTION_HOLD = None
    LIST_FIELDS = ["变更单号", "展位编号", "变更内容", "影响范围", "提出人", "审批结论", "备注"]
    REQUIRED_FIELDS = ["变更单号", "展位编号", "变更内容"]
    STATUS_ORDER = ["待审批", "已批准", "已驳回", "已执行"]
    ACTION_RULES = {"批准变更": "已批准", "驳回变更": "已驳回", "确认执行": "已执行"}
    NEGATIVE_ACTIONS = ["驳回变更"]
