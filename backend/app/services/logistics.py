"""物流进场领域服务：签收必须留签收人，异常单会进入押金扣款依据。"""

from __future__ import annotations

from typing import Any

from app.services import rules
from app.services.base import BaseModuleService
from app.services.rules import FieldError


class LogisticsService(BaseModuleService):
    MODULE = "logistics"
    ENTITY = "物流单"
    OPERATION_TERM = "登记到货"
    LIST_FIELDS = ["物流单号", "展位编号", "承运单位", "到货时间", "卸货位置", "签收人", "备注"]
    REQUIRED_FIELDS = ["物流单号", "展位编号", "承运单位"]
    STATUS_ORDER = ["待到货", "已到货", "已签收", "已异常"]
    ACTION_RULES = {"登记到货": "已到货", "确认签收": "已签收", "标记异常": "已异常"}
    TRANSITIONS = {
        "登记到货": (("待到货",), "已到货"),
        "确认签收": (("已到货",), "已签收"),
        "标记异常": (("待到货", "已到货"), "已异常"),
    }
    TERMINAL_STATUSES = ("已签收", "已异常")
    NEGATIVE_ACTIONS = ["标记异常"]
    LINK_FIELDS = {"展位编号": "booth"}
    UNIQUE_FIELDS = ("物流单号",)

    def _validate_create(self, entry: dict[str, Any]) -> None:
        arrival = str(entry.get("到货时间") or "").strip()
        if arrival:
            rules.require_date(arrival, "到货时间")

    def _before_action(self, entry: dict[str, Any], action: str) -> None:
        if action == "登记到货":
            if not str(entry.get("卸货位置") or "").strip():
                raise FieldError("登记到货前必须填写卸货位置")
        if action == "确认签收":
            if not str(entry.get("签收人") or "").strip():
                raise FieldError("确认签收必须填写签收人")
        if action == "标记异常":
            if not str(entry.get("备注") or "").strip():
                raise FieldError("标记异常必须写明异常情况")

    def _snapshot_extra(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {"abnormal_orders": len([row for row in rows if row.get("status") == "已异常"])}
