"""物流进场领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class LogisticsService(BaseModuleService):
    MODULE = "logistics"
    ENTITY = "物流单"
    OPERATION_TERM = "登记到货"
    ACTION_HOLD = None
    LIST_FIELDS = ["物流单号", "展位编号", "承运单位", "到货时间", "卸货位置", "签收人", "备注"]
    REQUIRED_FIELDS = ["物流单号", "展位编号", "承运单位"]
    STATUS_ORDER = ["待到货", "已到货", "已签收", "已异常"]
    ACTION_RULES = {"登记到货": "已到货", "确认签收": "已签收", "标记异常": "已异常"}
    NEGATIVE_ACTIONS = []
