"""图纸会审领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ReviewService(BaseModuleService):
    MODULE = "review"
    ENTITY = "会审单"
    OPERATION_TERM = "开始会审"
    ACTION_HOLD = None
    LIST_FIELDS = ["会审单号", "图纸编号", "会审人", "会审时间", "意见条数", "会审结论", "备注"]
    REQUIRED_FIELDS = ["会审单号", "图纸编号", "会审人"]
    STATUS_ORDER = ["待会审", "会审中", "已通过", "已退回"]
    ACTION_RULES = {"开始会审": "会审中", "通过会审": "已通过", "退回会审": "已退回"}
    NEGATIVE_ACTIONS = []
