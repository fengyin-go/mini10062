"""加班申请领域服务：加班人数不得超过实际在场人数，同一展位同一时段不得重复批准。"""

from __future__ import annotations

from typing import Any

from app.services import rules
from app.services.base import BaseModuleService
from app.services.rules import FieldError


class OvertimeService(BaseModuleService):
    MODULE = "overtime"
    ENTITY = "加班单"
    OPERATION_TERM = "批准加班"
    LIST_FIELDS = ["加班单号", "展位编号", "加班时段", "加班人数", "申请人", "审批结论", "备注"]
    REQUIRED_FIELDS = ["加班单号", "展位编号", "加班时段"]
    STATUS_ORDER = ["待审批", "已批准", "已驳回", "已执行"]
    ACTION_RULES = {"批准加班": "已批准", "驳回加班": "已驳回", "确认执行": "已执行"}
    TRANSITIONS = {
        "批准加班": (("待审批",), "已批准"),
        "驳回加班": (("待审批",), "已驳回"),
        "确认执行": (("已批准",), "已执行"),
    }
    TERMINAL_STATUSES = ("已驳回", "已执行")
    NEGATIVE_ACTIONS = ["驳回加班"]
    LINK_FIELDS = {"展位编号": "booth"}
    UNIQUE_FIELDS = ("加班单号",)

    def _normalize_created(self, entry: dict[str, Any]) -> None:
        entry["加班人数"] = rules.require_integer(entry.get("加班人数") or 0, "加班人数", minimum=1)

    def _before_action(self, entry: dict[str, Any], action: str) -> None:
        booth_code = entry["展位编号"]
        if action == "批准加班":
            booth = rules.booth_of(booth_code)
            if booth is None or booth.get("status") not in ("已分配", "搭建中"):
                raise FieldError(f"展位 {booth_code} 未处于可施工状态，不能批准加班")
            people = rules.require_integer(entry.get("加班人数") or 0, "加班人数", minimum=1)
            on_site = len(rules.on_site_entries(booth_code))
            if people > on_site:
                raise FieldError(
                    f"加班人数 {people} 超过展位 {booth_code} 实际在场人数 {on_site}，不能批准"
                )
            duplicated = [
                row["加班单号"] for row in rules.rows_of("overtime")
                if row.get("id") != entry.get("id")
                and row.get("展位编号") == booth_code
                and row.get("加班时段") == entry["加班时段"]
                and row.get("status") in ("已批准", "已执行")
            ]
            if duplicated:
                raise FieldError(
                    f"展位 {booth_code} 在 {entry['加班时段']} 已有生效加班单"
                    f"（{duplicated[0]}），不能重复批准"
                )
        if action == "驳回加班":
            if not str(entry.get("备注") or "").strip():
                raise FieldError("驳回加班必须写明驳回原因")

    def _apply_action(self, entry: dict[str, Any], action: str) -> None:
        if action in ("批准加班", "驳回加班"):
            entry["审批结论"] = self.ACTION_RULES[action]

    def _snapshot_extra(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {"approved_people": sum(
            int(row.get("加班人数") or 0) for row in rows if row.get("status") == "已批准"
        )}
