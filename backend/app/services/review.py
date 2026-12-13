"""图纸会审领域服务：意见条数决定结论，结论回写图纸并作废同展位的旧生效版本。"""

from __future__ import annotations

from typing import Any

from app.services import rules
from app.services.base import BaseModuleService
from app.services.rules import FieldError


class ReviewService(BaseModuleService):
    MODULE = "review"
    ENTITY = "会审单"
    OPERATION_TERM = "开始会审"
    LIST_FIELDS = ["会审单号", "图纸编号", "会审人", "会审时间", "意见条数", "会审结论", "备注"]
    REQUIRED_FIELDS = ["会审单号", "图纸编号"]
    STATUS_ORDER = ["待会审", "会审中", "已通过", "已退回"]
    ACTION_RULES = {"开始会审": "会审中", "通过会审": "已通过", "退回会审": "已退回"}
    TRANSITIONS = {
        "开始会审": (("待会审",), "会审中"),
        "通过会审": (("会审中",), "已通过"),
        "退回会审": (("会审中",), "已退回"),
    }
    TERMINAL_STATUSES = ("已通过", "已退回")
    LINK_FIELDS = {"图纸编号": "drawing"}
    UNIQUE_FIELDS = ("会审单号",)
    WRITES_TO = ("drawing",)

    def _normalize_created(self, entry: dict[str, Any]) -> None:
        entry["意见条数"] = rules.require_integer(entry.get("意见条数") or 0, "意见条数", minimum=0)

    def _validate_create(self, entry: dict[str, Any]) -> None:
        drawing = rules.find_by("drawing", "图纸编号", entry["图纸编号"])
        if drawing is None:
            raise FieldError(f"图纸编号 {entry['图纸编号']} 不存在")
        if drawing.get("status") != "待会审":
            raise FieldError(
                f"图纸 {entry['图纸编号']} 当前为「{drawing.get('status')}」，"
                "只有待会审的图纸才能开出会审单"
            )

    def _before_action(self, entry: dict[str, Any], action: str) -> None:
        drawing = rules.find_by("drawing", "图纸编号", entry["图纸编号"])
        if drawing is None:
            raise FieldError(f"图纸编号 {entry['图纸编号']} 不存在")
        if action == "开始会审":
            if drawing.get("status") != "待会审":
                raise FieldError(
                    f"图纸 {entry['图纸编号']} 当前为「{drawing.get('status')}」，不能开始会审"
                )
            if not str(entry.get("会审人") or "").strip():
                raise FieldError("开始会审前必须指定会审人")
        if action == "通过会审":
            comments = rules.require_integer(entry.get("意见条数") or 0, "意见条数", minimum=0)
            if comments:
                raise FieldError(
                    f"会审单 {entry['会审单号']} 还有 {comments} 条意见未闭环，不能通过会审"
                )
            if not str(entry.get("会审结论") or "").strip():
                raise FieldError("通过会审必须写明会审结论")
        if action == "退回会审":
            comments = rules.require_integer(entry.get("意见条数") or 0, "意见条数", minimum=0)
            if comments < 1:
                raise FieldError("退回会审必须至少登记 1 条意见")
            if not str(entry.get("会审结论") or "").strip():
                raise FieldError("退回会审必须写明会审结论")

    def _after_action(self, entry: dict[str, Any], action: str) -> None:
        if action not in ("通过会审", "退回会审"):
            return
        drawing = rules.find_by("drawing", "图纸编号", entry["图纸编号"])
        if drawing is None:
            return
        target = "已通过" if action == "通过会审" else "已退回"
        drawing["status"] = target
        drawing["审核结论"] = str(entry.get("会审结论") or "").strip() or target
        drawing["pending"] = False
        drawing["_version"] = int(drawing.get("_version", 1)) + 1
        trace = list(drawing.get("_trace") or [])
        trace.append({"action": action, "from": "待会审", "to": target})
        drawing["_trace"] = trace[-20:]
        if action != "通过会审":
            return
        for other in rules.rows_of("drawing"):
            if (other.get("展位编号") == drawing.get("展位编号")
                    and other.get("id") != drawing.get("id")
                    and other.get("status") == "已通过"):
                other["status"] = "已退回"
                other["审核结论"] = f"已被 {drawing['图纸编号']} 替代"
                other["pending"] = False
                other["_version"] = int(other.get("_version", 1)) + 1
                other_trace = list(other.get("_trace") or [])
                other_trace.append({"action": "版本替代", "from": "已通过", "to": "已退回"})
                other["_trace"] = other_trace[-20:]

    def _snapshot_extra(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "with_open_comments": len([
                row for row in rows
                if row.get("status") == "会审中" and int(row.get("意见条数") or 0) > 0
            ]),
        }
