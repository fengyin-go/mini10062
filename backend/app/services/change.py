"""变更单领域服务：批准后按影响范围把已生效的下游记录打回重做，并留下回写条数。"""

from __future__ import annotations

from typing import Any

from app.services import rules
from app.services.base import BaseModuleService
from app.services.rules import FieldError

IMPACT_SCOPES = ("电路", "图纸", "展品", "结构")
# 影响范围 -> (被回写的模块, 需要打回的状态, 打回后的状态)
ROLLBACK_PLAN = {
    "电路": ("wiring", "已验收", "待施工"),
    "图纸": ("drawing", "已通过", "待会审"),
    "展品": ("exhibit", "已入场", "已报备"),
    "结构": ("node", "施工中", "未开始"),
}


class ChangeService(BaseModuleService):
    MODULE = "change"
    ENTITY = "变更单"
    OPERATION_TERM = "批准变更"
    LIST_FIELDS = [
        "变更单号", "展位编号", "变更内容", "影响范围", "提出人",
        "审批结论", "回写条数", "备注",
    ]
    REQUIRED_FIELDS = ["变更单号", "展位编号", "变更内容", "影响范围"]
    STATUS_ORDER = ["待审批", "已批准", "已驳回", "已执行"]
    ACTION_RULES = {"批准变更": "已批准", "驳回变更": "已驳回", "确认执行": "已执行"}
    TRANSITIONS = {
        "批准变更": (("待审批",), "已批准"),
        "驳回变更": (("待审批",), "已驳回"),
        "确认执行": (("已批准",), "已执行"),
    }
    TERMINAL_STATUSES = ("已驳回", "已执行")
    NEGATIVE_ACTIONS = ["驳回变更"]
    SYSTEM_FIELDS = ("回写条数",)
    LINK_FIELDS = {"展位编号": "booth"}
    UNIQUE_FIELDS = ("变更单号",)
    WRITES_TO = ("wiring", "drawing", "exhibit", "node", "review")

    def _validate_create(self, entry: dict[str, Any]) -> None:
        rules.require_choice(entry["影响范围"], "影响范围", IMPACT_SCOPES)

    def _before_action(self, entry: dict[str, Any], action: str) -> None:
        booth_code = entry["展位编号"]
        if action == "批准变更":
            booth = rules.booth_of(booth_code)
            if booth is None or booth.get("status") not in ("已分配", "搭建中"):
                raise FieldError(f"展位 {booth_code} 未处于可施工状态，不能批准变更")
            rules.require_choice(entry["影响范围"], "影响范围", IMPACT_SCOPES)
        if action == "驳回变更":
            if not str(entry.get("备注") or "").strip():
                raise FieldError("驳回变更必须写明驳回原因")
        if action == "确认执行":
            module, source, _ = ROLLBACK_PLAN[entry["影响范围"]]
            affected = [
                row for row in rules.rows_of(module)
                if row.get("展位编号") == booth_code and row.get("status") == source
            ]
            if not affected:
                raise FieldError(
                    f"展位 {booth_code} 没有处于「{source}」的{entry['影响范围']}记录，"
                    "变更单无可回写对象，不能确认执行"
                )

    def _apply_action(self, entry: dict[str, Any], action: str) -> None:
        if action in ("批准变更", "驳回变更"):
            entry["审批结论"] = self.ACTION_RULES[action]
        if action == "确认执行":
            module, source, target = ROLLBACK_PLAN[entry["影响范围"]]
            booth_code = entry["展位编号"]
            touched = 0
            for row in rules.live_rows(module):
                if row.get("展位编号") != booth_code or row.get("status") != source:
                    continue
                row["status"] = target
                row["pending"] = True
                row["abnormal"] = True
                row["_version"] = int(row.get("_version", 1)) + 1
                trace = list(row.get("_trace") or [])
                trace.append({"action": f"变更回写 {entry['变更单号']}", "from": source, "to": target})
                row["_trace"] = trace[-20:]
                touched += 1
                if module == "drawing":
                    for review in rules.live_rows("review"):
                        if review.get("图纸编号") == row.get("图纸编号") and review.get("status") == "已通过":
                            review["status"] = "待会审"
                            review["pending"] = True
                            review["_version"] = int(review.get("_version", 1)) + 1
                            review_trace = list(review.get("_trace") or [])
                            review_trace.append({
                                "action": f"变更回写 {entry['变更单号']}",
                                "from": "已通过", "to": "待会审",
                            })
                            review["_trace"] = review_trace[-20:]
            entry["回写条数"] = touched
            entry["审批结论"] = f"已执行：回写 {touched} 条{entry['影响范围']}记录"

    def _validate_update(self, entry, fields):
        self._validate_create(entry)

    def _snapshot_extra(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {"rewritten_total": sum(int(row.get("回写条数") or 0) for row in rows)}
