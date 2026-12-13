"""搭建商领域服务：资质口径、暂停后的承接限制与清退前的在场核对。"""

from __future__ import annotations

from typing import Any

from app.services import rules
from app.services.base import BaseModuleService
from app.services.rules import FieldError

QUALIFICATION_LEVELS = ("一级", "二级", "三级")


class ContractorService(BaseModuleService):
    MODULE = "contractor"
    ENTITY = "搭建商"
    OPERATION_TERM = "准入搭建商"
    LIST_FIELDS = ["搭建商编号", "单位名称", "资质等级", "联系人", "联系电话", "准入状态", "备注"]
    REQUIRED_FIELDS = ["搭建商编号", "单位名称", "资质等级"]
    STATUS_ORDER = ["待审核", "已准入", "已暂停", "已清退"]
    ACTION_RULES = {"准入搭建商": "已准入", "暂停搭建商": "已暂停", "清退搭建商": "已清退"}
    TRANSITIONS = {
        "准入搭建商": (("待审核", "已暂停"), "已准入"),
        "暂停搭建商": (("已准入",), "已暂停"),
        "清退搭建商": (("已暂停",), "已清退"),
    }
    TERMINAL_STATUSES = ("已清退",)
    UNIQUE_FIELDS = ("搭建商编号",)

    def _validate_create(self, entry: dict[str, Any]) -> None:
        rules.require_choice(entry.get("资质等级"), "资质等级", QUALIFICATION_LEVELS)
        phone = str(entry.get("联系电话") or "").strip()
        if phone and not (phone.isdigit() and len(phone) == 11):
            raise FieldError(f"联系电话必须是 11 位数字，当前为「{phone}」")

    def _before_action(self, entry: dict[str, Any], action: str) -> None:
        code = entry["搭建商编号"]
        if action == "准入搭建商":
            rules.require_choice(entry.get("资质等级"), "资质等级", QUALIFICATION_LEVELS)
            phone = str(entry.get("联系电话") or "").strip()
            if not phone:
                raise FieldError("准入前必须填写联系电话")
            if not (phone.isdigit() and len(phone) == 11):
                raise FieldError(f"联系电话必须是 11 位数字，当前为「{phone}」")
        if action == "清退搭建商":
            building = [
                row["展位编号"] for row in rules.rows_of("booth")
                if row.get("承接搭建商") == code and row.get("status") == "搭建中"
            ]
            if building:
                raise FieldError(
                    f"搭建商 {code} 还有 {len(building)} 个搭建中展位"
                    f"（{'、'.join(building[:3])}），不能清退"
                )
            on_site = [
                row["进场单号"] for row in rules.rows_of("entry")
                if row.get("status") == "已进场"
                and rules.booth_of(row.get("展位编号")) is not None
                and rules.booth_of(row.get("展位编号")).get("承接搭建商") == code
            ]
            if on_site:
                raise FieldError(
                    f"搭建商 {code} 还有 {len(on_site)} 名施工人员在场"
                    f"（{'、'.join(on_site[:3])}），不能清退"
                )

    def _apply_action(self, entry: dict[str, Any], action: str) -> None:
        entry["准入状态"] = self.ACTION_RULES[action]

    def _validate_update(self, entry, fields):
        self._validate_create(entry)

    def _snapshot_extra(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        holding = {
            row.get("承接搭建商") for row in rules.rows_of("booth")
            if row.get("status") in ("已分配", "搭建中")
        }
        return {"holding_booths": len([row for row in rows if row["搭建商编号"] in holding])}
