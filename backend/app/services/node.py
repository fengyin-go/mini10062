"""施工节点领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class NodeService(BaseModuleService):
    MODULE = "node"
    ENTITY = "施工节点"
    OPERATION_TERM = "开始节点"
    ACTION_HOLD = None
    LIST_FIELDS = ["节点编号", "展位编号", "节点名称", "计划完成日", "实际完成日", "负责人", "备注"]
    REQUIRED_FIELDS = ["节点编号", "展位编号", "节点名称"]
    STATUS_ORDER = ["未开始", "施工中", "已完成", "已滞后"]
    ACTION_RULES = {"开始节点": "施工中", "完成节点": "已完成", "标记滞后": "已滞后"}
    NEGATIVE_ACTIONS = []
