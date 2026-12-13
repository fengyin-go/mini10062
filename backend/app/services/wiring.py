"""电路布线领域服务：回路唯一、额定功率阈值与整改重做口径。"""

from __future__ import annotations

from typing import Any

from app.services import rules
from app.services.base import BaseModuleService
from app.services.rules import FieldError

CIRCUIT_POWER_LIMIT = 30.0


class WiringService(BaseModuleService):
    MODULE = "wiring"
    ENTITY = "布线单"
    OPERATION_TERM = "完成布线"
    LIST_FIELDS = ["布线单号", "展位编号", "回路编号", "额定功率", "施工人", "验收结论", "备注"]
    REQUIRED_FIELDS = ["布线单号", "展位编号", "回路编号"]
    STATUS_ORDER = ["待施工", "已布线", "已验收", "已整改"]
    ACTION_RULES = {"完成布线": "已布线", "验收布线": "已验收", "要求整改": "已整改"}
    TRANSITIONS = {
        "完成布线": (("待施工", "已整改"), "已布线"),
        "验收布线": (("已布线",), "已验收"),
        "要求整改": (("已布线",), "已整改"),
    }
    TERMINAL_STATUSES = ("已验收",)
    NEGATIVE_ACTIONS = ["要求整改"]
    LINK_FIELDS = {"展位编号": "booth"}
    UNIQUE_FIELDS = ("布线单号",)

    def _normalize_created(self, entry: dict[str, Any]) -> None:
        entry["额定功率"] = rules.require_number(entry.get("额定功率") or 0, "额定功率", minimum=0.1)

    def _before_action(self, entry: dict[str, Any], action: str) -> None:
        booth_code = entry["展位编号"]
        if action == "完成布线":
            booth = rules.booth_of(booth_code)
            if booth is None or booth.get("status") not in ("已分配", "搭建中"):
                raise FieldError(f"展位 {booth_code} 未处于可施工状态，不能布线")
            duplicated = [
                row["布线单号"] for row in rules.rows_of("wiring")
                if row.get("id") != entry.get("id")
                and row.get("展位编号") == booth_code
                and row.get("回路编号") == entry["回路编号"]
                and row.get("status") in ("已布线", "已验收")
            ]
            if duplicated:
                raise FieldError(
                    f"展位 {booth_code} 的回路 {entry['回路编号']} 已有生效布线单"
                    f"（{duplicated[0]}），不能重复布线"
                )
            if not str(entry.get("施工人") or "").strip():
                raise FieldError("完成布线前必须填写施工人")
        if action == "验收布线":
            power = rules.require_number(entry.get("额定功率") or 0, "额定功率", minimum=0.1)
            if power > CIRCUIT_POWER_LIMIT:
                raise FieldError(
                    f"回路 {entry['回路编号']} 额定功率 {power:g}kW 超过单回路上限 "
                    f"{CIRCUIT_POWER_LIMIT:g}kW，不能验收，请先要求整改"
                )
        if action == "要求整改":
            if not str(entry.get("备注") or "").strip():
                raise FieldError("要求整改必须写明整改要求")

    def _apply_action(self, entry: dict[str, Any], action: str) -> None:
        if action == "验收布线":
            entry["验收结论"] = entry.get("验收结论") or "验收合格"
        if action == "要求整改":
            entry["验收结论"] = f"需整改：{str(entry.get('备注') or '').strip()}"

    def _snapshot_extra(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "over_limit": len([
                row for row in rows
                if float(row.get("额定功率") or 0) > CIRCUIT_POWER_LIMIT
            ]),
        }
