"""撤展单领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DismantleService(BaseModuleService):
    MODULE = "dismantle"
    ENTITY = "撤展单"
    OPERATION_TERM = "开始撤展"
    ACTION_HOLD = None
    LIST_FIELDS = ["撤展单号", "展位编号", "撤展时间", "拆除范围", "清理确认", "核验人", "备注"]
    REQUIRED_FIELDS = ["撤展单号", "展位编号", "撤展时间"]
    STATUS_ORDER = ["待撤展", "撤展中", "已清理", "已核验"]
    ACTION_RULES = {"开始撤展": "撤展中", "确认清理": "已清理", "核验撤展": "已核验"}
    NEGATIVE_ACTIONS = []
