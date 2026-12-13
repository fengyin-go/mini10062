"""展品清单领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ExhibitService(BaseModuleService):
    MODULE = "exhibit"
    ENTITY = "展品"
    OPERATION_TERM = "报备展品"
    ACTION_HOLD = None
    LIST_FIELDS = ["展品编号", "展位编号", "展品名称", "件数", "价值声明", "保管人", "备注"]
    REQUIRED_FIELDS = ["展品编号", "展位编号", "展品名称"]
    STATUS_ORDER = ["待报备", "已报备", "已入场", "已撤出"]
    ACTION_RULES = {"报备展品": "已报备", "登记入场": "已入场", "登记撤出": "已撤出"}
    NEGATIVE_ACTIONS = []
