"""通知公告领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class NoticeService(BaseModuleService):
    MODULE = "notice"
    ENTITY = "通知"
    OPERATION_TERM = "发布通知"
    ACTION_HOLD = None
    LIST_FIELDS = ["通知编号", "展会编号", "通知标题", "发布范围", "发布人", "发布时间", "备注"]
    REQUIRED_FIELDS = ["通知编号", "展会编号", "通知标题"]
    STATUS_ORDER = ["草稿", "已发布", "已撤回", "已归档"]
    ACTION_RULES = {"发布通知": "已发布", "撤回通知": "已撤回", "归档通知": "已归档"}
    NEGATIVE_ACTIONS = ["撤回通知"]
