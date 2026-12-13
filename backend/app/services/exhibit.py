"""展品清单领域服务：入场依赖物流签收，撤出依赖撤展单已经启动。"""

from __future__ import annotations

from typing import Any

from app.services import rules
from app.services.base import BaseModuleService
from app.services.rules import FieldError


class ExhibitService(BaseModuleService):
    MODULE = "exhibit"
    ENTITY = "展品"
    OPERATION_TERM = "报备展品"
    LIST_FIELDS = ["展品编号", "展位编号", "展品名称", "件数", "价值声明", "保管人", "备注"]
    REQUIRED_FIELDS = ["展品编号", "展位编号", "展品名称"]
    STATUS_ORDER = ["待报备", "已报备", "已入场", "已撤出"]
    ACTION_RULES = {"报备展品": "已报备", "登记入场": "已入场", "登记撤出": "已撤出"}
    TRANSITIONS = {
        "报备展品": (("待报备",), "已报备"),
        "登记入场": (("已报备",), "已入场"),
        "登记撤出": (("已入场",), "已撤出"),
    }
    TERMINAL_STATUSES = ("已撤出",)
    LINK_FIELDS = {"展位编号": "booth"}
    UNIQUE_FIELDS = ("展品编号",)

    def _normalize_created(self, entry: dict[str, Any]) -> None:
        entry["件数"] = rules.require_integer(entry.get("件数") or 0, "件数", minimum=1)
        declared = str(entry.get("价值声明") or "").strip()
        if declared:
            entry["价值声明"] = rules.require_number(declared, "价值声明", minimum=0.0)

    def _before_action(self, entry: dict[str, Any], action: str) -> None:
        booth_code = entry["展位编号"]
        if action == "登记入场":
            booth = rules.booth_of(booth_code)
            if booth is None or booth.get("status") not in ("已分配", "搭建中", "已验收"):
                raise FieldError(f"展位 {booth_code} 未处于可入场状态")
            arrived = [
                row for row in rules.rows_of("logistics")
                if row.get("展位编号") == booth_code
                and row.get("status") in ("已到货", "已签收")
            ]
            if not arrived:
                raise FieldError(
                    f"展位 {booth_code} 还没有已到货或已签收的物流单，展品不能登记入场"
                )
            unsafe = rules.open_safety_rectifications(booth_code)
            if unsafe:
                raise FieldError(f"展位 {booth_code} 有需整改安全检查未复检，展品不能入场")
            if not str(entry.get("保管人") or "").strip():
                raise FieldError("登记入场前必须填写保管人")
        if action == "登记撤出":
            started = [
                row for row in rules.rows_of("dismantle")
                if row.get("展位编号") == booth_code
                and row.get("status") in ("撤展中", "已清理", "已核验")
            ]
            if not started:
                raise FieldError(f"展位 {booth_code} 还没有开始撤展，展品不能登记撤出")

    def _snapshot_extra(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {"inside": len([row for row in rows if row.get("status") == "已入场"])}
