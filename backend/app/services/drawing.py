"""图纸版本领域服务：提交会审时自动开单，结论由会审单回写，不允许绕过会审直接通过。"""

from __future__ import annotations

from typing import Any

from app.services import rules
from app.services.base import BaseModuleService
from app.services.rules import FieldError


class DrawingService(BaseModuleService):
    MODULE = "drawing"
    ENTITY = "图纸"
    OPERATION_TERM = "提交会审"
    LIST_FIELDS = ["图纸编号", "展位编号", "版本号", "设计人", "提交时间", "审核结论", "备注"]
    REQUIRED_FIELDS = ["图纸编号", "展位编号", "版本号"]
    STATUS_ORDER = ["草稿", "待会审", "已通过", "已退回"]
    ACTION_RULES = {"提交会审": "待会审", "通过图纸": "已通过", "退回图纸": "已退回"}
    TRANSITIONS = {
        "提交会审": (("草稿", "已退回"), "待会审"),
        "通过图纸": (("待会审",), "已通过"),
        "退回图纸": (("待会审",), "已退回"),
    }
    TERMINAL_STATUSES = ("已通过", "已退回")
    LINK_FIELDS = {"展位编号": "booth"}
    UNIQUE_FIELDS = ("图纸编号",)
    UNIQUE_TOGETHER = (("展位编号", "版本号"),)
    WRITES_TO = ("review",)

    def _validate_create(self, entry: dict[str, Any]) -> None:
        booth = rules.booth_of(entry["展位编号"])
        if booth is None:
            raise FieldError(f"展位编号 {entry['展位编号']} 不存在")
        if booth.get("status") not in ("已分配", "搭建中"):
            raise FieldError(
                f"展位 {entry['展位编号']} 当前为「{booth.get('status')}」，"
                "只有已分配或搭建中的展位才能登记图纸"
            )

    def _before_action(self, entry: dict[str, Any], action: str) -> None:
        if action == "提交会审":
            booth = rules.booth_of(entry["展位编号"])
            if booth is None or booth.get("status") not in ("已分配", "搭建中"):
                raise FieldError(f"展位 {entry['展位编号']} 未处于可施工状态，不能提交会审")
            open_review = [
                row for row in rules.rows_of("review")
                if row.get("图纸编号") == entry["图纸编号"]
                and row.get("status") in ("待会审", "会审中")
            ]
            if open_review:
                raise FieldError(
                    f"图纸 {entry['图纸编号']} 已有未结会审单"
                    f"（{open_review[0]['会审单号']}），不能重复提交"
                )
            if not str(entry.get("设计人") or "").strip():
                raise FieldError("提交会审前必须填写设计人")
        if action == "通过图纸":
            approved = [
                row for row in rules.rows_of("review")
                if row.get("图纸编号") == entry["图纸编号"] and row.get("status") == "已通过"
            ]
            if not approved:
                raise FieldError(
                    f"图纸 {entry['图纸编号']} 没有已通过的会审单，不能直接通过图纸"
                )
        if action == "退回图纸":
            if not str(entry.get("备注") or "").strip():
                raise FieldError("退回图纸必须写明退回原因")

    def _apply_action(self, entry: dict[str, Any], action: str) -> None:
        if action == "通过图纸":
            entry["审核结论"] = entry.get("审核结论") or "会审通过"
        if action == "退回图纸":
            entry["审核结论"] = f"退回：{str(entry.get('备注') or '').strip()}"

    def _after_action(self, entry: dict[str, Any], action: str) -> None:
        if action != "提交会审":
            return
        review_rows = rules.live_rows("review")
        review_rows.append({
            "id": rules.next_id("review"),
            "会审单号": f"RV-{entry['图纸编号']}",
            "图纸编号": entry["图纸编号"],
            "会审人": "",
            "会审时间": str(entry.get("提交时间") or ""),
            "意见条数": 0,
            "会审结论": "",
            "备注": f"由图纸 {entry['图纸编号']} 第 {entry['版本号']} 版自动开单",
            "status": "待会审",
            "pending": True,
            "abnormal": False,
            "_version": 1,
            "_trace": [{"action": "自动开单", "from": "", "to": "待会审"}],
        })

    def _snapshot_extra(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {"waiting_review": len([row for row in rows if row.get("status") == "待会审"])}
