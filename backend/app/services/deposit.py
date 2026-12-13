"""押金结算领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DepositService(BaseModuleService):
    MODULE = "deposit"
    ENTITY = "押金单"
    OPERATION_TERM = "核算押金"
    ACTION_HOLD = None
    LIST_FIELDS = ["押金单号", "展位编号", "押金金额", "扣款金额", "结算人", "结算时间", "备注"]
    REQUIRED_FIELDS = ["押金单号", "展位编号", "押金金额"]
    STATUS_ORDER = ["待结算", "已核算", "已退还", "已扣款"]
    ACTION_RULES = {"核算押金": "已核算", "退还押金": "已退还", "执行扣款": "已扣款"}
    NEGATIVE_ACTIONS = []
