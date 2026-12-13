"""撤展单领域服务：撤展前展位必须已验收，清理前展品与人员必须全部离场。"""

from __future__ import annotations

from typing import Any

from app.services import rules
from app.services.base import BaseModuleService
from app.services.rules import FieldError


class DismantleService(BaseModuleService):
    MODULE = "dismantle"
    ENTITY = "撤展单"
    OPERATION_TERM = "开始撤展"
    LIST_FIELDS = ["撤展单号", "展位编号", "撤展时间", "拆除范围", "清理确认", "核验人", "备注"]
    REQUIRED_FIELDS = ["撤展单号", "展位编号", "撤展时间"]
    STATUS_ORDER = ["待撤展", "撤展中", "已清理", "已核验"]
    ACTION_RULES = {"开始撤展": "撤展中", "确认清理": "已清理", "核验撤展": "已核验"}
    TRANSITIONS = {
        "开始撤展": (("待撤展",), "撤展中"),
        "确认清理": (("撤展中",), "已清理"),
        "核验撤展": (("已清理",), "已核验"),
    }
    TERMINAL_STATUSES = ("已核验",)
    LINK_FIELDS = {"展位编号": "booth"}
    UNIQUE_FIELDS = ("撤展单号",)

    def _validate_create(self, entry: dict[str, Any]) -> None:
        rules.require_date(entry["撤展时间"], "撤展时间")

    def _before_action(self, entry: dict[str, Any], action: str) -> None:
        booth_code = entry["展位编号"]
        if action == "开始撤展":
            booth = rules.booth_of(booth_code)
            if booth is None or booth.get("status") != "已验收":
                raise FieldError(
                    f"展位 {booth_code} 尚未验收，不能开始撤展"
                )
            if not str(entry.get("拆除范围") or "").strip():
                raise FieldError("开始撤展前必须填写拆除范围")
        if action == "确认清理":
            remaining = [
                row["展品编号"] for row in rules.rows_of("exhibit")
                if row.get("展位编号") == booth_code and row.get("status") != "已撤出"
            ]
            if remaining:
                raise FieldError(
                    f"展位 {booth_code} 还有 {len(remaining)} 件展品未撤出"
                    f"（{'、'.join(remaining[:3])}），不能确认清理"
                )
            on_site = rules.on_site_entries(booth_code)
            if on_site:
                raise FieldError(
                    f"展位 {booth_code} 还有 {len(on_site)} 名施工人员未离场"
                    f"（{'、'.join(item['进场单号'] for item in on_site[:3])}），不能确认清理"
                )
        if action == "核验撤展":
            if not str(entry.get("清理确认") or "").strip():
                raise FieldError("核验撤展前必须填写清理确认")
            if not str(entry.get("核验人") or "").strip():
                raise FieldError("核验撤展前必须填写核验人")
            open_items = rules.open_accept_rectifications(booth_code)
            if open_items:
                raise FieldError(
                    f"展位 {booth_code} 还有 {len(open_items)} 张需整改验收单未复验，不能核验撤展"
                )

    def _snapshot_extra(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {"verified": len([row for row in rows if row.get("status") == "已核验"])}
