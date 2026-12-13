"""押金结算领域服务：按未闭环的整改与异常单核算扣款，并把依据写进押金单。"""

from __future__ import annotations

from typing import Any

from app.services import rules
from app.services.base import BaseModuleService
from app.services.rules import FieldError

ACCEPT_PENALTY = 500.0
SAFETY_PENALTY = 300.0
LOGISTICS_PENALTY = 200.0


class DepositService(BaseModuleService):
    MODULE = "deposit"
    ENTITY = "押金单"
    OPERATION_TERM = "核算押金"
    LIST_FIELDS = [
        "押金单号", "展位编号", "押金金额", "扣款金额", "结算人",
        "结算时间", "扣款依据", "备注",
    ]
    REQUIRED_FIELDS = ["押金单号", "展位编号", "押金金额"]
    STATUS_ORDER = ["待结算", "已核算", "已退还", "已扣款"]
    ACTION_RULES = {"核算押金": "已核算", "退还押金": "已退还", "执行扣款": "已扣款"}
    TRANSITIONS = {
        "核算押金": (("待结算",), "已核算"),
        "退还押金": (("已核算",), "已退还"),
        "执行扣款": (("已核算",), "已扣款"),
    }
    TERMINAL_STATUSES = ("已退还", "已扣款")
    NEGATIVE_ACTIONS = ["执行扣款"]
    SYSTEM_FIELDS = ("扣款金额", "扣款依据")
    LINK_FIELDS = {"展位编号": "booth"}
    UNIQUE_FIELDS = ("押金单号",)

    def _normalize_created(self, entry: dict[str, Any]) -> None:
        entry["押金金额"] = rules.require_number(entry["押金金额"], "押金金额", minimum=0.01)
        if not str(entry.get("扣款金额") or "").strip():
            entry["扣款金额"] = 0.0

    def _before_action(self, entry: dict[str, Any], action: str) -> None:
        booth_code = entry["展位编号"]
        if action == "核算押金":
            verified = [
                row for row in rules.rows_of("dismantle")
                if row.get("展位编号") == booth_code and row.get("status") == "已核验"
            ]
            if not verified:
                raise FieldError(f"展位 {booth_code} 的撤展单尚未核验，不能核算押金")
        if action == "退还押金":
            deduction = rules.require_number(entry.get("扣款金额") or 0, "扣款金额", minimum=0.0)
            if deduction > 0:
                raise FieldError(
                    f"押金单 {entry['押金单号']} 已核算出扣款 {deduction:g} 元，不能退还押金"
                )
        if action == "执行扣款":
            deduction = rules.require_number(entry.get("扣款金额") or 0, "扣款金额", minimum=0.0)
            if deduction <= 0:
                raise FieldError(
                    f"押金单 {entry['押金单号']} 扣款金额为 0，没有可执行的扣款"
                )
            deposit = rules.require_number(entry.get("押金金额") or 0, "押金金额", minimum=0.0)
            if deduction > deposit:
                raise FieldError(
                    f"扣款金额 {deduction:g} 元超过押金金额 {deposit:g} 元，不能执行扣款"
                )

    def _apply_action(self, entry: dict[str, Any], action: str) -> None:
        if action != "核算押金":
            return
        booth_code = entry["展位编号"]
        accept_open = rules.open_accept_rectifications(booth_code)
        safety_open = rules.open_safety_rectifications(booth_code)
        abnormal_logistics = [
            row for row in rules.rows_of("logistics")
            if row.get("展位编号") == booth_code and row.get("status") == "已异常"
        ]
        raw = (
            len(accept_open) * ACCEPT_PENALTY
            + len(safety_open) * SAFETY_PENALTY
            + len(abnormal_logistics) * LOGISTICS_PENALTY
        )
        deposit = float(entry.get("押金金额") or 0)
        deduction = min(raw, deposit)
        entry["扣款金额"] = deduction
        parts = [
            f"未复验验收单 {len(accept_open)} 张×{ACCEPT_PENALTY:g}",
            f"未复检安全检查 {len(safety_open)} 张×{SAFETY_PENALTY:g}",
            f"异常物流单 {len(abnormal_logistics)} 张×{LOGISTICS_PENALTY:g}",
        ]
        if raw > deposit:
            parts.append(f"合计 {raw:g} 元超过押金，按押金 {deposit:g} 元封顶")
        entry["扣款依据"] = "；".join(parts)

    def _snapshot_extra(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "deduction_total": sum(float(row.get("扣款金额") or 0) for row in rows),
            "awaiting_settlement": len([row for row in rows if row.get("status") == "已核算"]),
        }
