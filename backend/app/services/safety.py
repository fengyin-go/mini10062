"""安全检查领域服务：需整改即停工，把在施工节点一并打成滞后，复检后解除。"""

from __future__ import annotations

from typing import Any

from app.services import rules
from app.services.base import BaseModuleService
from app.services.rules import FieldError


class SafetyService(BaseModuleService):
    MODULE = "safety"
    ENTITY = "安全检查"
    OPERATION_TERM = "登记通过"
    LIST_FIELDS = ["检查单号", "展位编号", "检查项", "检查结论", "检查人", "检查时间", "备注"]
    REQUIRED_FIELDS = ["检查单号", "展位编号", "检查项"]
    STATUS_ORDER = ["待检查", "已通过", "需整改", "已复检"]
    ACTION_RULES = {"登记通过": "已通过", "要求整改": "需整改", "完成复检": "已复检"}
    TRANSITIONS = {
        "登记通过": (("待检查",), "已通过"),
        "要求整改": (("待检查",), "需整改"),
        "完成复检": (("需整改",), "已复检"),
    }
    TERMINAL_STATUSES = ("已通过", "已复检")
    NEGATIVE_ACTIONS = ["要求整改"]
    LINK_FIELDS = {"展位编号": "booth"}
    UNIQUE_FIELDS = ("检查单号",)
    WRITES_TO = ("booth", "node")

    def _before_action(self, entry: dict[str, Any], action: str) -> None:
        if action == "登记通过":
            if not str(entry.get("检查人") or "").strip():
                raise FieldError("登记通过必须填写检查人")
        if action == "要求整改":
            if not str(entry.get("备注") or "").strip():
                raise FieldError("要求整改必须写明整改要求")
        if action == "完成复检":
            if not str(entry.get("检查结论") or "").strip():
                raise FieldError("完成复检必须写明复检结论")

    def _apply_action(self, entry: dict[str, Any], action: str) -> None:
        if action == "要求整改":
            entry["检查结论"] = f"需整改：{str(entry.get('备注') or '').strip()}"

    def _after_action(self, entry: dict[str, Any], action: str) -> None:
        booth_code = entry["展位编号"]
        booth = rules.booth_of(booth_code)
        if action == "要求整改":
            if booth is not None:
                booth["abnormal"] = True
            for node in rules.live_rows("node"):
                if node.get("展位编号") == booth_code and node.get("status") == "施工中":
                    node["status"] = "已滞后"
                    node["pending"] = True
                    node["abnormal"] = True
                    node["_version"] = int(node.get("_version", 1)) + 1
                    trace = list(node.get("_trace") or [])
                    trace.append({"action": "安全停工", "from": "施工中", "to": "已滞后"})
                    node["_trace"] = trace[-20:]
            return
        if action == "完成复检" and booth is not None:
            still_open = rules.open_safety_rectifications(booth_code)
            booth["abnormal"] = bool(still_open)

    def _snapshot_extra(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {"blocking": len([row for row in rows if row.get("status") == "需整改"])}
