"""展会登记领域服务：展期口径、搭建期准入与闭幕清场核对。"""

from __future__ import annotations

from typing import Any

from app.services import rules
from app.services.base import BaseModuleService
from app.services.rules import FieldError


class ExpoService(BaseModuleService):
    MODULE = "expo"
    ENTITY = "展会"
    OPERATION_TERM = "确认展会"
    LIST_FIELDS = ["展会编号", "展会名称", "展馆名称", "开展日期", "撤展日期", "主办负责人", "备注"]
    REQUIRED_FIELDS = ["展会编号", "展会名称", "展馆名称"]
    STATUS_ORDER = ["筹备中", "已确认", "搭建期", "已闭幕"]
    ACTION_RULES = {"确认展会": "已确认", "进入搭建": "搭建期", "闭幕展会": "已闭幕"}
    TRANSITIONS = {
        "确认展会": (("筹备中",), "已确认"),
        "进入搭建": (("已确认",), "搭建期"),
        "闭幕展会": (("搭建期",), "已闭幕"),
    }
    TERMINAL_STATUSES = ("已闭幕",)
    UNIQUE_FIELDS = ("展会编号",)
    WRITES_TO = ("booth", "dismantle")

    def _validate_create(self, entry: dict[str, Any]) -> None:
        open_day = str(entry.get("开展日期") or "").strip()
        close_day = str(entry.get("撤展日期") or "").strip()
        if open_day and close_day:
            start = rules.require_date(open_day, "开展日期")
            end = rules.require_date(close_day, "撤展日期")
            if end < start:
                raise FieldError(f"撤展日期 {end} 不能早于开展日期 {start}")

    def _before_action(self, entry: dict[str, Any], action: str) -> None:
        code = entry["展会编号"]
        if action == "进入搭建":
            booths = [row for row in rules.rows_of("booth") if row.get("展会编号") == code]
            if not booths:
                raise FieldError(f"展会 {code} 还没有任何展位，不能进入搭建期")
            unassigned = [row["展位编号"] for row in booths if row.get("status") == "待分配"]
            if unassigned:
                raise FieldError(
                    f"展会 {code} 还有 {len(unassigned)} 个展位未分配"
                    f"（{'、'.join(unassigned[:3])}），不能进入搭建期"
                )
        if action == "闭幕展会":
            unfinished = [
                row["展位编号"] for row in rules.rows_of("booth")
                if row.get("展会编号") == code and row.get("status") != "已验收"
            ]
            if unfinished:
                raise FieldError(
                    f"展会 {code} 还有 {len(unfinished)} 个展位未验收"
                    f"（{'、'.join(unfinished[:3])}），不能闭幕"
                )
            pending_dismantle = [
                row["撤展单号"] for row in rules.rows_of("dismantle")
                if row.get("展位编号") in {
                    item["展位编号"] for item in rules.rows_of("booth")
                    if item.get("展会编号") == code
                } and row.get("status") != "已核验"
            ]
            if pending_dismantle:
                raise FieldError(
                    f"展会 {code} 还有 {len(pending_dismantle)} 张撤展单未核验"
                    f"（{'、'.join(pending_dismantle[:3])}），不能闭幕"
                )

    def _snapshot_extra(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        booth_rows = rules.rows_of("booth")
        return {
            "booth_total": len(booth_rows),
            "expo_with_booth": len({row.get("展会编号") for row in booth_rows}),
        }
