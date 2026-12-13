"""加班申请领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class OvertimeService(BaseModuleService):
    MODULE = "overtime"
    ENTITY = "加班单"
    OPERATION_TERM = "批准加班"
    ACTION_HOLD = None
    LIST_FIELDS = ["加班单号", "展位编号", "加班时段", "加班人数", "申请人", "审批结论", "备注"]
    REQUIRED_FIELDS = ["加班单号", "展位编号", "加班时段"]
    STATUS_ORDER = ["待审批", "已批准", "已驳回", "已执行"]
    ACTION_RULES = {"批准加班": "已批准", "驳回加班": "已驳回", "确认执行": "已执行"}
    NEGATIVE_ACTIONS = ["驳回加班"]
