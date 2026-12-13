"""进场单领域服务：图纸、证件、搭建商与安全整改四道前置全部满足才放行进场。"""

from __future__ import annotations

from typing import Any

from app.services import rules
from app.services.base import BaseModuleService
from app.services.rules import FieldError


class EntryService(BaseModuleService):
    MODULE = "entry"
    ENTITY = "进场单"
    OPERATION_TERM = "核验进场"
    LIST_FIELDS = ["进场单号", "展位编号", "施工人员", "进场时间", "携带工具", "核验人", "备注"]
    REQUIRED_FIELDS = ["进场单号", "展位编号", "施工人员"]
    STATUS_ORDER = ["待核验", "已进场", "已离场", "已拒绝"]
    ACTION_RULES = {"核验进场": "已进场", "登记离场": "已离场", "拒绝进场": "已拒绝"}
    TRANSITIONS = {
        "核验进场": (("待核验",), "已进场"),
        "登记离场": (("已进场",), "已离场"),
        "拒绝进场": (("待核验",), "已拒绝"),
    }
    TERMINAL_STATUSES = ("已离场", "已拒绝")
    NEGATIVE_ACTIONS = ["拒绝进场"]
    LINK_FIELDS = {"展位编号": "booth"}
    UNIQUE_FIELDS = ("进场单号",)

    def _before_action(self, entry: dict[str, Any], action: str) -> None:
        booth_code = entry["展位编号"]
        booth = rules.booth_of(booth_code)
        if action == "核验进场":
            if booth is None:
                raise FieldError(f"展位编号 {booth_code} 不存在")
            if booth.get("status") not in ("已分配", "搭建中"):
                raise FieldError(
                    f"展位 {booth_code} 当前为「{booth.get('status')}」，不能核验进场"
                )
            if not rules.approved_drawings(booth_code):
                raise FieldError(f"展位 {booth_code} 没有已通过的图纸版本，不能放行进场")
            contractor = rules.contractor_of(booth.get("承接搭建商"))
            if contractor is None or contractor.get("status") != "已准入":
                raise FieldError("承接搭建商未处于已准入状态，不能放行进场")
            badges = [
                row for row in rules.rows_of("badge")
                if row.get("持证人") == entry["施工人员"]
                and row.get("展会编号") == booth.get("展会编号")
                and row.get("status") == "已发放"
            ]
            if not badges:
                raise FieldError(
                    f"施工人员 {entry['施工人员']} 没有展会 {booth.get('展会编号')} "
                    "的已发放证件，不能放行进场"
                )
            unsafe = rules.open_safety_rectifications(booth_code)
            if unsafe:
                raise FieldError(
                    f"展位 {booth_code} 有 {len(unsafe)} 张需整改安全检查未复检，暂停进场"
                )
            duplicated = [
                row["进场单号"] for row in rules.rows_of("entry")
                if row.get("id") != entry.get("id")
                and row.get("展位编号") == booth_code
                and row.get("施工人员") == entry["施工人员"]
                and row.get("status") == "已进场"
            ]
            if duplicated:
                raise FieldError(
                    f"施工人员 {entry['施工人员']} 已在展位 {booth_code} 场内"
                    f"（{duplicated[0]}），不能重复核验进场"
                )
            if not str(entry.get("核验人") or "").strip():
                raise FieldError("核验进场必须填写核验人")
        if action == "拒绝进场":
            if not str(entry.get("备注") or "").strip():
                raise FieldError("拒绝进场必须写明拒绝原因")

    def _snapshot_extra(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {"on_site": len([row for row in rows if row.get("status") == "已进场"])}
