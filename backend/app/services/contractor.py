"""搭建商领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ContractorService(BaseModuleService):
    MODULE = "contractor"
    ENTITY = "搭建商"
    OPERATION_TERM = "准入搭建商"
    ACTION_HOLD = None
    LIST_FIELDS = ["搭建商编号", "单位名称", "资质等级", "联系人", "联系电话", "准入状态", "备注"]
    REQUIRED_FIELDS = ["搭建商编号", "单位名称", "资质等级"]
    STATUS_ORDER = ["待审核", "已准入", "已暂停", "已清退"]
    ACTION_RULES = {"准入搭建商": "已准入", "暂停搭建商": "已暂停", "清退搭建商": "已清退"}
    NEGATIVE_ACTIONS = []
