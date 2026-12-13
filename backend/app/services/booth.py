"""展位分配领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class BoothService(BaseModuleService):
    MODULE = "booth"
    ENTITY = "展位"
    OPERATION_TERM = "分配展位"
    ACTION_HOLD = None
    LIST_FIELDS = ["展位编号", "展会编号", "展商名称", "展位面积", "展位类型", "分配人", "备注"]
    REQUIRED_FIELDS = ["展位编号", "展会编号", "展商名称"]
    STATUS_ORDER = ["待分配", "已分配", "搭建中", "已验收"]
    ACTION_RULES = {"分配展位": "已分配", "开始搭建": "搭建中", "验收展位": "已验收"}
    NEGATIVE_ACTIONS = []
