"""应急联络领域服务：离岗必须先说明，替换时必须存在同岗位的接手人。"""

from __future__ import annotations

from typing import Any

from app.services import rules
from app.services.base import BaseModuleService
from app.services.rules import FieldError


class ContactService(BaseModuleService):
    MODULE = "contact"
    ENTITY = "联络人"
    OPERATION_TERM = "确认在岗"
    LIST_FIELDS = ["联络编号", "展会编号", "联络人", "岗位职责", "值班电话", "在岗状态", "备注"]
    REQUIRED_FIELDS = ["联络编号", "展会编号", "联络人", "岗位职责"]
    STATUS_ORDER = ["待确认", "在岗", "离岗", "已替换"]
    ACTION_RULES = {"确认在岗": "在岗", "登记离岗": "离岗", "替换联络人": "已替换"}
    TRANSITIONS = {
        "确认在岗": (("待确认",), "在岗"),
        "登记离岗": (("在岗",), "离岗"),
        "替换联络人": (("离岗",), "已替换"),
    }
    TERMINAL_STATUSES = ("已替换",)
    LINK_FIELDS = {"展会编号": "expo"}
    UNIQUE_FIELDS = ("联络编号",)

    def _validate_create(self, entry: dict[str, Any]) -> None:
        phone = str(entry.get("值班电话") or "").strip()
        if phone and not (phone.isdigit() and len(phone) == 11):
            raise FieldError(f"值班电话必须是 11 位数字，当前为「{phone}」")

    def _before_action(self, entry: dict[str, Any], action: str) -> None:
        if action == "确认在岗":
            phone = str(entry.get("值班电话") or "").strip()
            if not phone:
                raise FieldError("确认在岗前必须填写值班电话")
            if not (phone.isdigit() and len(phone) == 11):
                raise FieldError(f"值班电话必须是 11 位数字，当前为「{phone}」")
            duplicated = [
                row["联络编号"] for row in rules.rows_of("contact")
                if row.get("id") != entry.get("id")
                and row.get("展会编号") == entry["展会编号"]
                and row.get("岗位职责") == entry["岗位职责"]
                and row.get("status") == "在岗"
            ]
            if duplicated:
                raise FieldError(
                    f"展会 {entry['展会编号']} 的岗位「{entry['岗位职责']}」已有在岗联络人"
                    f"（{duplicated[0]}），不能重复确认在岗"
                )
        if action == "登记离岗":
            if not str(entry.get("备注") or "").strip():
                raise FieldError("登记离岗必须写明离岗原因")
        if action == "替换联络人":
            successor = [
                row for row in rules.rows_of("contact")
                if row.get("id") != entry.get("id")
                and row.get("展会编号") == entry["展会编号"]
                and row.get("岗位职责") == entry["岗位职责"]
                and row.get("status") in ("待确认", "在岗")
            ]
            if not successor:
                raise FieldError(
                    f"展会 {entry['展会编号']} 的岗位「{entry['岗位职责']}」没有可接手的联络人，"
                    "不能登记替换"
                )

    def _apply_action(self, entry: dict[str, Any], action: str) -> None:
        entry["在岗状态"] = self.ACTION_RULES[action]

    def _snapshot_extra(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {"on_duty": len([row for row in rows if row.get("status") == "在岗"])}
