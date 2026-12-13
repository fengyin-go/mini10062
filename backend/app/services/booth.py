"""展位分配领域服务：承接搭建商准入、图纸放行与验收前置的汇合点。"""

from __future__ import annotations

from typing import Any

from app.services import rules
from app.services.base import BaseModuleService
from app.services.rules import FieldError


class BoothService(BaseModuleService):
    MODULE = "booth"
    ENTITY = "展位"
    OPERATION_TERM = "分配展位"
    LIST_FIELDS = [
        "展位编号", "展会编号", "展商名称", "展位面积", "展位类型",
        "分配人", "承接搭建商", "备注",
    ]
    REQUIRED_FIELDS = ["展位编号", "展会编号", "展商名称"]
    STATUS_ORDER = ["待分配", "已分配", "搭建中", "已验收"]
    ACTION_RULES = {"分配展位": "已分配", "开始搭建": "搭建中", "验收展位": "已验收"}
    TRANSITIONS = {
        "分配展位": (("待分配",), "已分配"),
        "开始搭建": (("已分配",), "搭建中"),
        "验收展位": (("搭建中",), "已验收"),
    }
    TERMINAL_STATUSES = ("已验收",)
    LINK_FIELDS = {"展会编号": "expo", "承接搭建商": "contractor"}
    UNIQUE_FIELDS = ("展位编号",)

    def _normalize_created(self, entry: dict[str, Any]) -> None:
        area = str(entry.get("展位面积") or "").strip()
        if area:
            entry["展位面积"] = rules.require_number(area, "展位面积", minimum=1.0)

    def _before_action(self, entry: dict[str, Any], action: str) -> None:
        code = entry["展位编号"]
        if action == "分配展位":
            expo = rules.expo_of(entry["展会编号"])
            if expo is None:
                raise FieldError(f"展会编号 {entry['展会编号']} 不存在")
            if expo.get("status") not in ("已确认", "搭建期"):
                raise FieldError(
                    f"展会 {expo['展会编号']} 当前为「{expo.get('status')}」，"
                    "只有已确认或搭建期的展会才能分配展位"
                )
            contractor_code = str(entry.get("承接搭建商") or "").strip()
            if not contractor_code:
                raise FieldError("分配展位前必须填写承接搭建商")
            contractor = rules.contractor_of(contractor_code)
            if contractor is None:
                raise FieldError(f"搭建商 {contractor_code} 不存在")
            if contractor.get("status") != "已准入":
                raise FieldError(
                    f"搭建商 {contractor_code} 当前为「{contractor.get('status')}」，"
                    "只有已准入的搭建商才能承接展位"
                )
            if not str(entry.get("展位面积") or "").strip():
                raise FieldError("分配展位前必须填写展位面积")
        if action == "开始搭建":
            expo = rules.expo_of(entry["展会编号"])
            if expo is None or expo.get("status") != "搭建期":
                raise FieldError(f"展会 {entry['展会编号']} 尚未进入搭建期，展位不能开始搭建")
            contractor = rules.contractor_of(entry.get("承接搭建商"))
            if contractor is None or contractor.get("status") != "已准入":
                raise FieldError("承接搭建商未处于已准入状态，展位不能开始搭建")
            if not rules.approved_drawings(code):
                raise FieldError(f"展位 {code} 还没有已通过的图纸版本，不能开始搭建")
        if action == "验收展位":
            rectifications = rules.open_accept_rectifications(code)
            if rectifications:
                raise FieldError(
                    f"展位 {code} 还有 {len(rectifications)} 张需整改验收单未复验"
                    f"（{'、'.join(item['验收单号'] for item in rectifications[:3])}）"
                )
            unsafe = rules.open_safety_rectifications(code)
            if unsafe:
                raise FieldError(f"展位 {code} 还有 {len(unsafe)} 张需整改安全检查未复检，不能验收")
            unfinished = [
                row["布线单号"] for row in rules.rows_of("wiring")
                if row.get("展位编号") == code and row.get("status") != "已验收"
            ]
            if unfinished:
                raise FieldError(
                    f"展位 {code} 还有 {len(unfinished)} 张布线单未验收"
                    f"（{'、'.join(unfinished[:3])}）"
                )
            unfinished_nodes = [
                row["节点编号"] for row in rules.rows_of("node")
                if row.get("展位编号") == code and row.get("status") != "已完成"
            ]
            if unfinished_nodes:
                raise FieldError(
                    f"展位 {code} 还有 {len(unfinished_nodes)} 个施工节点未完成"
                    f"（{'、'.join(unfinished_nodes[:3])}）"
                )

    def _snapshot_extra(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "blocked_by_safety": len([
                row for row in rows if rules.open_safety_rectifications(row["展位编号"])
            ]),
        }
