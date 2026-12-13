"""图纸版本领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DrawingService(BaseModuleService):
    MODULE = "drawing"
    ENTITY = "图纸"
    OPERATION_TERM = "提交会审"
    ACTION_HOLD = None
    LIST_FIELDS = ["图纸编号", "展位编号", "版本号", "设计人", "提交时间", "审核结论", "备注"]
    REQUIRED_FIELDS = ["图纸编号", "展位编号", "版本号"]
    STATUS_ORDER = ["草稿", "待会审", "已通过", "已退回"]
    ACTION_RULES = {"提交会审": "待会审", "通过图纸": "已通过", "退回图纸": "已退回"}
    NEGATIVE_ACTIONS = []
