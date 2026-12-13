"""搭建日志领域服务：同一展位的日志必须按记录时间顺序提交，退回必须写明原因。"""

from __future__ import annotations

from typing import Any

from app.services import rules
from app.services.base import BaseModuleService
from app.services.rules import FieldError


class BuildlogService(BaseModuleService):
    MODULE = "buildlog"
    ENTITY = "搭建日志"
    OPERATION_TERM = "提交日志"
    LIST_FIELDS = ["日志编号", "展位编号", "记录人", "记录时间", "当日进展", "次日计划", "备注"]
    REQUIRED_FIELDS = ["日志编号", "展位编号", "记录人", "记录时间"]
    STATUS_ORDER = ["待提交", "已提交", "已审阅", "已退回"]
    ACTION_RULES = {"提交日志": "已提交", "审阅日志": "已审阅", "退回日志": "已退回"}
    TRANSITIONS = {
        "提交日志": (("待提交", "已退回"), "已提交"),
        "审阅日志": (("已提交",), "已审阅"),
        "退回日志": (("已提交",), "已退回"),
    }
    TERMINAL_STATUSES = ("已审阅",)
    NEGATIVE_ACTIONS = ["退回日志"]
    LINK_FIELDS = {"展位编号": "booth"}
    UNIQUE_FIELDS = ("日志编号",)

    def _validate_create(self, entry: dict[str, Any]) -> None:
        rules.require_date(entry["记录时间"], "记录时间")

    def _before_action(self, entry: dict[str, Any], action: str) -> None:
        booth_code = entry["展位编号"]
        if action == "提交日志":
            booth = rules.booth_of(booth_code)
            if booth is None or booth.get("status") not in ("已分配", "搭建中"):
                raise FieldError(f"展位 {booth_code} 未处于可施工状态，不能提交搭建日志")
            if not str(entry.get("当日进展") or "").strip():
                raise FieldError("提交日志前必须填写当日进展")
            current = rules.require_date(entry["记录时间"], "记录时间")
            later = [
                row["日志编号"] for row in rules.rows_of("buildlog")
                if row.get("id") != entry.get("id")
                and row.get("展位编号") == booth_code
                and row.get("status") in ("已提交", "已审阅")
                and str(row.get("记录时间") or "") > str(entry.get("记录时间") or "")
            ]
            if later:
                raise FieldError(
                    f"展位 {booth_code} 已有记录时间更晚的日志（{later[0]}），"
                    f"不能补交 {current} 的日志"
                )
        if action == "退回日志":
            if not str(entry.get("备注") or "").strip():
                raise FieldError("退回日志必须写明退回原因")

    def _snapshot_extra(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {"awaiting_review": len([row for row in rows if row.get("status") == "已提交"])}
