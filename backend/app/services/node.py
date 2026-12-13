"""施工节点领域服务：前置节点未完成不得开工，超期完成必须有已批准的加班单。"""

from __future__ import annotations

from typing import Any

from app.services import rules
from app.services.base import BaseModuleService
from app.services.rules import FieldError


class NodeService(BaseModuleService):
    MODULE = "node"
    ENTITY = "施工节点"
    OPERATION_TERM = "开始节点"
    LIST_FIELDS = [
        "节点编号", "展位编号", "节点名称", "计划完成日", "实际完成日",
        "负责人", "前置节点", "备注",
    ]
    REQUIRED_FIELDS = ["节点编号", "展位编号", "节点名称", "计划完成日"]
    STATUS_ORDER = ["未开始", "施工中", "已完成", "已滞后"]
    ACTION_RULES = {"开始节点": "施工中", "完成节点": "已完成", "标记滞后": "已滞后"}
    TRANSITIONS = {
        "开始节点": (("未开始", "已滞后"), "施工中"),
        "完成节点": (("施工中",), "已完成"),
        "标记滞后": (("未开始", "施工中"), "已滞后"),
    }
    TERMINAL_STATUSES = ("已完成",)
    NEGATIVE_ACTIONS = ["标记滞后"]
    LINK_FIELDS = {"展位编号": "booth"}
    UNIQUE_FIELDS = ("节点编号",)

    @staticmethod
    def _predecessors(entry: dict[str, Any]) -> list[str]:
        raw = str(entry.get("前置节点") or "").strip()
        return [item.strip() for item in raw.replace("，", ",").split(",") if item.strip()]

    def _validate_create(self, entry: dict[str, Any]) -> None:
        rules.require_date(entry["计划完成日"], "计划完成日")
        self._validate_predecessors(entry)

    def _validate_update(self, entry: dict[str, Any], fields: tuple[str, ...]) -> None:
        if "前置节点" in fields:
            self._validate_predecessors(entry)
        if "计划完成日" in fields:
            rules.require_date(entry["计划完成日"], "计划完成日")

    def _validate_predecessors(self, entry: dict[str, Any]) -> None:
        code = entry["节点编号"]
        for predecessor in self._predecessors(entry):
            if predecessor == code:
                raise FieldError(f"节点 {code} 不能把自己列为前置节点")
            found = rules.find_by("node", "节点编号", predecessor)
            if found is None:
                raise FieldError(f"前置节点 {predecessor} 不存在")
            if found.get("展位编号") != entry["展位编号"]:
                raise FieldError(
                    f"前置节点 {predecessor} 属于展位 {found.get('展位编号')}，"
                    f"不能挂到展位 {entry['展位编号']} 的节点上"
                )
        self._reject_cycle(entry)

    def _reject_cycle(self, entry: dict[str, Any]) -> None:
        graph = {
            row["节点编号"]: [
                item.strip() for item in str(row.get("前置节点") or "").replace("，", ",").split(",")
                if item.strip()
            ]
            for row in rules.rows_of("node")
        }
        graph[entry["节点编号"]] = self._predecessors(entry)
        seen: set[str] = set()
        stack = list(graph[entry["节点编号"]])
        while stack:
            current = stack.pop()
            if current == entry["节点编号"]:
                raise FieldError(
                    f"前置节点 {entry['节点编号']} 会形成循环依赖，请调整节点顺序"
                )
            if current in seen:
                continue
            seen.add(current)
            stack.extend(graph.get(current, []))

    def _before_action(self, entry: dict[str, Any], action: str) -> None:
        booth_code = entry["展位编号"]
        if action == "开始节点":
            booth = rules.booth_of(booth_code)
            if booth is None or booth.get("status") not in ("已分配", "搭建中"):
                raise FieldError(f"展位 {booth_code} 未处于可施工状态，节点不能开工")
            blocking = [
                row["节点编号"] for row in rules.rows_of("node")
                if row.get("status") != "已完成"
                and row["节点编号"] in self._predecessors(entry)
            ]
            if blocking:
                raise FieldError(
                    f"节点 {entry['节点编号']} 的前置节点 {'、'.join(blocking)} 尚未完成，不能开工"
                )
            unsafe = rules.open_safety_rectifications(booth_code)
            if unsafe:
                raise FieldError(f"展位 {booth_code} 有需整改安全检查未复检，节点不能开工")
        if action == "完成节点":
            actual = str(entry.get("实际完成日") or "").strip()
            if not actual:
                raise FieldError("完成节点必须填写实际完成日")
            finished = rules.require_date(actual, "实际完成日")
            planned = rules.require_date(entry["计划完成日"], "计划完成日")
            if finished > planned:
                approved = [
                    row["加班单号"] for row in rules.rows_of("overtime")
                    if row.get("展位编号") == booth_code
                    and row.get("status") in ("已批准", "已执行")
                ]
                if not approved:
                    raise FieldError(
                        f"节点 {entry['节点编号']} 实际完成日 {finished} 晚于计划完成日 {planned}，"
                        "必须有已批准的加班单才能按超期完成"
                    )
        if action == "标记滞后":
            if not str(entry.get("备注") or "").strip():
                raise FieldError("标记滞后必须写明滞后原因")

    def _snapshot_extra(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "blocked": len([
                row for row in rows
                if row.get("status") in ("未开始", "已滞后") and self._predecessors(row)
            ]),
        }
