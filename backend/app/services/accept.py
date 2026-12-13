"""验收单领域服务：不同验收项目各自核对下游记录，全部闭环才能通过。"""

from __future__ import annotations

from typing import Any

from app.services import rules
from app.services.base import BaseModuleService
from app.services.rules import FieldError

ACCEPT_ITEMS = ("结构", "电路", "消防", "展品")


class AcceptService(BaseModuleService):
    MODULE = "accept"
    ENTITY = "验收单"
    OPERATION_TERM = "通过验收"
    LIST_FIELDS = ["验收单号", "展位编号", "验收项目", "验收结论", "验收人", "验收时间", "备注"]
    REQUIRED_FIELDS = ["验收单号", "展位编号", "验收项目"]
    STATUS_ORDER = ["待验收", "已通过", "需整改", "已复验"]
    ACTION_RULES = {"通过验收": "已通过", "要求整改": "需整改", "完成复验": "已复验"}
    TRANSITIONS = {
        "通过验收": (("待验收",), "已通过"),
        "要求整改": (("待验收",), "需整改"),
        "完成复验": (("需整改",), "已复验"),
    }
    TERMINAL_STATUSES = ("已通过", "已复验")
    NEGATIVE_ACTIONS = ["要求整改"]
    LINK_FIELDS = {"展位编号": "booth"}
    UNIQUE_FIELDS = ("验收单号",)
    UNIQUE_TOGETHER = (("展位编号", "验收项目"),)

    def _validate_create(self, entry: dict[str, Any]) -> None:
        rules.require_choice(entry["验收项目"], "验收项目", ACCEPT_ITEMS)

    def _before_action(self, entry: dict[str, Any], action: str) -> None:
        booth_code = entry["展位编号"]
        if action == "通过验收":
            booth = rules.booth_of(booth_code)
            if booth is None or booth.get("status") != "搭建中":
                raise FieldError(
                    f"展位 {booth_code} 当前为「{booth.get('status') if booth else '不存在'}」，"
                    "只有搭建中的展位才能通过验收"
                )
            if not str(entry.get("验收人") or "").strip():
                raise FieldError("通过验收必须填写验收人")
            others = [
                row["验收单号"] for row in rules.rows_of("accept")
                if row.get("id") != entry.get("id")
                and row.get("展位编号") == booth_code
                and row.get("status") == "需整改"
            ]
            if others:
                raise FieldError(
                    f"展位 {booth_code} 还有需整改验收单未复验（{'、'.join(others[:3])}），"
                    "不能通过本项验收"
                )
            item = entry["验收项目"]
            if item == "电路":
                unfinished = [
                    row["布线单号"] for row in rules.rows_of("wiring")
                    if row.get("展位编号") == booth_code and row.get("status") != "已验收"
                ]
                if unfinished:
                    raise FieldError(
                        f"展位 {booth_code} 还有 {len(unfinished)} 张布线单未验收"
                        f"（{'、'.join(unfinished[:3])}），电路验收不能通过"
                    )
            if item == "消防":
                unsafe = rules.open_safety_rectifications(booth_code)
                if unsafe:
                    raise FieldError(f"展位 {booth_code} 有需整改安全检查未复检，消防验收不能通过")
            if item == "结构":
                unfinished_nodes = [
                    row["节点编号"] for row in rules.rows_of("node")
                    if row.get("展位编号") == booth_code and row.get("status") != "已完成"
                ]
                if unfinished_nodes:
                    raise FieldError(
                        f"展位 {booth_code} 还有 {len(unfinished_nodes)} 个施工节点未完成"
                        f"（{'、'.join(unfinished_nodes[:3])}），结构验收不能通过"
                    )
            if item == "展品":
                undeclared = [
                    row["展品编号"] for row in rules.rows_of("exhibit")
                    if row.get("展位编号") == booth_code and row.get("status") == "待报备"
                ]
                if undeclared:
                    raise FieldError(
                        f"展位 {booth_code} 还有 {len(undeclared)} 件展品未报备"
                        f"（{'、'.join(undeclared[:3])}），展品验收不能通过"
                    )
        if action == "要求整改":
            if not str(entry.get("备注") or "").strip():
                raise FieldError("要求整改必须写明整改要求")
        if action == "完成复验":
            if not str(entry.get("验收结论") or "").strip():
                raise FieldError("完成复验必须写明复验结论")

    def _apply_action(self, entry: dict[str, Any], action: str) -> None:
        if action == "要求整改":
            entry["验收结论"] = f"需整改：{str(entry.get('备注') or '').strip()}"

    def _validate_update(self, entry, fields):
        self._validate_create(entry)

    def _snapshot_extra(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {"blocking": len([row for row in rows if row.get("status") == "需整改"])}
