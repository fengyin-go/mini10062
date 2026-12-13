"""展会登记领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ExpoService(BaseModuleService):
    MODULE = "expo"
    ENTITY = "展会"
    OPERATION_TERM = "确认展会"
    ACTION_HOLD = None
    LIST_FIELDS = ["展会编号", "展会名称", "展馆名称", "开展日期", "撤展日期", "主办负责人", "备注"]
    REQUIRED_FIELDS = ["展会编号", "展会名称", "展馆名称"]
    STATUS_ORDER = ["筹备中", "已确认", "搭建期", "已闭幕"]
    ACTION_RULES = {"确认展会": "已确认", "进入搭建": "搭建期", "闭幕展会": "已闭幕"}
    NEGATIVE_ACTIONS = []
