"""证件发放领域服务：发放受展会状态与重复持证限制，回收前必须确认人已离场。"""

from __future__ import annotations

from typing import Any

from app.services import rules
from app.services.base import BaseModuleService
from app.services.rules import FieldError


class BadgeService(BaseModuleService):
    MODULE = "badge"
    ENTITY = "证件"
    OPERATION_TERM = "发放证件"
    LIST_FIELDS = ["证件编号", "展会编号", "持证人", "证件类型", "有效期限", "发放人", "备注"]
    REQUIRED_FIELDS = ["证件编号", "展会编号", "持证人"]
    STATUS_ORDER = ["待制作", "已发放", "已回收", "已作废"]
    ACTION_RULES = {"发放证件": "已发放", "回收证件": "已回收", "作废证件": "已作废"}
    TRANSITIONS = {
        "发放证件": (("待制作",), "已发放"),
        "回收证件": (("已发放",), "已回收"),
        "作废证件": (("待制作", "已发放"), "已作废"),
    }
    TERMINAL_STATUSES = ("已回收", "已作废")
    NEGATIVE_ACTIONS = ["作废证件"]
    LINK_FIELDS = {"展会编号": "expo"}
    UNIQUE_FIELDS = ("证件编号",)
    UNIQUE_TOGETHER = (("展会编号", "持证人", "证件类型"),)

    def _validate_create(self, entry: dict[str, Any]) -> None:
        valid = str(entry.get("有效期限") or "").strip()
        if valid:
            rules.require_date(valid, "有效期限")

    def _before_action(self, entry: dict[str, Any], action: str) -> None:
        if action == "发放证件":
            expo = rules.expo_of(entry["展会编号"])
            if expo is None:
                raise FieldError(f"展会编号 {entry['展会编号']} 不存在")
            if expo.get("status") not in ("已确认", "搭建期"):
                raise FieldError(
                    f"展会 {entry['展会编号']} 当前为「{expo.get('status')}」，不能发放证件"
                )
            if not str(entry.get("证件类型") or "").strip():
                raise FieldError("发放证件前必须填写证件类型")
            if not str(entry.get("有效期限") or "").strip():
                raise FieldError("发放证件前必须填写有效期限")
            rules.require_date(entry["有效期限"], "有效期限")
            duplicated = [
                row["证件编号"] for row in rules.rows_of("badge")
                if row.get("id") != entry.get("id")
                and row.get("展会编号") == entry["展会编号"]
                and row.get("持证人") == entry["持证人"]
                and row.get("证件类型") == entry["证件类型"]
                and row.get("status") == "已发放"
            ]
            if duplicated:
                raise FieldError(
                    f"持证人 {entry['持证人']} 已持有同类型有效证件"
                    f"（{duplicated[0]}），不能重复发放"
                )
        if action == "回收证件":
            on_site = [
                row["进场单号"] for row in rules.rows_of("entry")
                if row.get("施工人员") == entry["持证人"] and row.get("status") == "已进场"
            ]
            if on_site:
                raise FieldError(
                    f"持证人 {entry['持证人']} 还在场内（{on_site[0]}），不能回收证件"
                )
        if action == "作废证件":
            if not str(entry.get("备注") or "").strip():
                raise FieldError("作废证件必须写明作废原因")

    def _snapshot_extra(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {"active": len([row for row in rows if row.get("status") == "已发放"])}
