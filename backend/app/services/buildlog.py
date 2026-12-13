"""搭建日志领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class BuildlogService(BaseModuleService):
    MODULE = "buildlog"
    ENTITY = "搭建日志"
    OPERATION_TERM = "提交日志"
    ACTION_HOLD = None
    LIST_FIELDS = ["日志编号", "展位编号", "记录人", "记录时间", "当日进展", "次日计划", "备注"]
    REQUIRED_FIELDS = ["日志编号", "展位编号", "记录人"]
    STATUS_ORDER = ["待提交", "已提交", "已审阅", "已退回"]
    ACTION_RULES = {"提交日志": "已提交", "审阅日志": "已审阅", "退回日志": "已退回"}
    NEGATIVE_ACTIONS = []
