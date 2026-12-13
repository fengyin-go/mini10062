"""通知公告领域服务：发布时按发布范围实算送达人数，没有收件人就不允许发布。"""

from __future__ import annotations

from typing import Any

from app.services import rules
from app.services.base import BaseModuleService
from app.services.rules import FieldError

AUDIENCES = ("全部搭建商", "在岗联络人", "持证人员", "全体参展商")


class NoticeService(BaseModuleService):
    MODULE = "notice"
    ENTITY = "通知"
    OPERATION_TERM = "发布通知"
    LIST_FIELDS = [
        "通知编号", "展会编号", "通知标题", "发布范围", "发布人",
        "发布时间", "送达人数", "备注",
    ]
    REQUIRED_FIELDS = ["通知编号", "展会编号", "通知标题", "发布范围"]
    STATUS_ORDER = ["草稿", "已发布", "已撤回", "已归档"]
    ACTION_RULES = {"发布通知": "已发布", "撤回通知": "已撤回", "归档通知": "已归档"}
    TRANSITIONS = {
        "发布通知": (("草稿",), "已发布"),
        "撤回通知": (("已发布",), "已撤回"),
        "归档通知": (("已发布", "已撤回"), "已归档"),
    }
    TERMINAL_STATUSES = ("已归档",)
    NEGATIVE_ACTIONS = ["撤回通知"]
    SYSTEM_FIELDS = ("送达人数",)
    LINK_FIELDS = {"展会编号": "expo"}
    UNIQUE_FIELDS = ("通知编号",)

    def _validate_create(self, entry: dict[str, Any]) -> None:
        rules.require_choice(entry["发布范围"], "发布范围", AUDIENCES)

    def _validate_update(self, entry, fields):
        self._validate_create(entry)

    @staticmethod
    def _audience_size(expo_code: str, audience: str) -> int:
        if audience == "全部搭建商":
            return len([row for row in rules.rows_of("contractor") if row.get("status") == "已准入"])
        if audience == "在岗联络人":
            return len([
                row for row in rules.rows_of("contact")
                if row.get("展会编号") == expo_code and row.get("status") == "在岗"
            ])
        if audience == "持证人员":
            return len([
                row for row in rules.rows_of("badge")
                if row.get("展会编号") == expo_code and row.get("status") == "已发放"
            ])
        return len([
            row for row in rules.rows_of("booth")
            if row.get("展会编号") == expo_code and row.get("status") != "待分配"
        ])

    def _before_action(self, entry: dict[str, Any], action: str) -> None:
        if action != "发布通知":
            return
        expo = rules.expo_of(entry["展会编号"])
        if expo is None:
            raise FieldError(f"展会编号 {entry['展会编号']} 不存在")
        if expo.get("status") not in ("已确认", "搭建期"):
            raise FieldError(
                f"展会 {entry['展会编号']} 当前为「{expo.get('status')}」，不能发布通知"
            )
        rules.require_choice(entry["发布范围"], "发布范围", AUDIENCES)
        if not str(entry.get("发布人") or "").strip():
            raise FieldError("发布通知必须填写发布人")
        audience = entry["发布范围"]
        size = self._audience_size(entry["展会编号"], audience)
        if size <= 0:
            raise FieldError(
                f"发布范围「{audience}」在展会 {entry['展会编号']} 下没有任何收件人，不能发布"
            )

    def _apply_action(self, entry: dict[str, Any], action: str) -> None:
        if action == "发布通知":
            entry["送达人数"] = self._audience_size(entry["展会编号"], entry["发布范围"])
        if action == "撤回通知":
            entry["送达人数"] = 0

    def _snapshot_extra(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {"delivered_total": sum(int(row.get("送达人数") or 0) for row in rows)}
