"""模块服务基类：状态机、字段校验、请求幂等、并发版本与跨模块写入骨架。

各模块服务只声明自己的业务口径（允许的源状态、引用关系、唯一性、动作前后置条件），
事务、幂等回执、版本冲突和台账写回统一由这里执行，避免 20 个模块各写一遍。

业务拒绝一律抛 `_Reject`：它会穿出写事务让 SQLite 回滚，因此前置校验失败时
本模块和被回写的其它模块都不会留下半截改动。
"""

from __future__ import annotations

from typing import Any

from app.services.rules import FieldError, find_by, next_id
from app.store import store


class _Reject(Exception):
    """业务拒绝：穿出写事务以触发回滚。"""


class BaseModuleService:
    MODULE = ""
    ENTITY = ""
    OPERATION_TERM = ""
    LIST_FIELDS: list[str] = []
    REQUIRED_FIELDS: list[str] = []
    STATUS_ORDER: list[str] = []
    # 动作 -> 目标状态，供前端展示与路由校验使用。
    ACTION_RULES: dict[str, str] = {}
    # 动作 -> (允许的源状态集合, 目标状态)。缺省时退回 ACTION_RULES 且不做源状态限制。
    TRANSITIONS: dict[str, tuple[tuple[str, ...], str]] = {}
    NEGATIVE_ACTIONS: list[str] = []
    TERMINAL_STATUSES: tuple[str, ...] = ()
    # 本模块字段 -> 被引用模块，用于登记时核对引用对象真实存在。
    LINK_FIELDS: dict[str, str] = {}
    UNIQUE_FIELDS: tuple[str, ...] = ()
    UNIQUE_TOGETHER: tuple[tuple[str, ...], ...] = ()
    # 由动作计算出来的字段，不接受人工补录，避免绕过状态机直接改结论。
    SYSTEM_FIELDS: tuple[str, ...] = ()
    # 动作执行时会被改写的其它模块，必须和本模块落在同一个写事务里。
    WRITES_TO: tuple[str, ...] = ()

    # ------------------------------------------------------------------
    # 查询
    # ------------------------------------------------------------------
    def list_entries(
        self,
        *,
        filters: dict[str, str] | None = None,
        keyword: str | None = None,
        status: str | None = None,
        page: int = 1,
        size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        rows = list(store.rows(self.MODULE))
        for field, expected in (filters or {}).items():
            if field in self.LIST_FIELDS:
                rows = [
                    row for row in rows
                    if expected.casefold() in str(row.get(field, "")).casefold()
                ]
        if keyword and self.LIST_FIELDS:
            rows = [
                row for row in rows
                if any(keyword.casefold() in str(row.get(field, "")).casefold()
                       for field in self.LIST_FIELDS)
            ]
        if status:
            rows = [row for row in rows if row.get("status") == status]
        total = len(rows)
        start = (page - 1) * size
        return rows[start:start + size], total

    def get_entry(self, entry_id: int) -> dict[str, Any] | None:
        return store.find(self.MODULE, entry_id)

    def transaction_modules(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys((self.MODULE, *self.WRITES_TO)))

    # ------------------------------------------------------------------
    # 登记
    # ------------------------------------------------------------------
    def create_entry(
        self,
        values: dict[str, Any],
        *,
        request_key: str | None = None,
    ) -> tuple[dict[str, Any] | None, str]:
        try:
            with store.edit(*self.transaction_modules()):
                if request_key:
                    replay = self._replay(request_key, "登记", None)
                    if replay is not None:
                        return replay
                entry = self._create_entry(values)
                message = f"{self.ENTITY}已登记"
                if request_key:
                    store.save_receipt(
                        request_key, self.MODULE, entry["id"], "登记",
                        {"entry": entry, "message": message},
                    )
                return entry, message
        except (_Reject, FieldError) as exc:
            return None, str(exc)

    def _create_entry(self, values: dict[str, Any]) -> dict[str, Any]:
        missing = [
            field for field in self.REQUIRED_FIELDS
            if not str(values.get(field) or "").strip()
        ]
        if missing:
            raise _Reject(f"缺少必填字段：{'、'.join(missing)}")
        self._check_links(values)
        self._check_unique(values, None)
        entry: dict[str, Any] = {"id": next_id(self.MODULE)}
        entry.update({field: values.get(field) for field in self.LIST_FIELDS})
        entry["status"] = self.STATUS_ORDER[0]
        entry["pending"] = True
        entry["abnormal"] = False
        entry["_version"] = 1
        entry["_trace"] = [{"action": "登记", "from": "", "to": self.STATUS_ORDER[0]}]
        self._normalize_created(entry)
        self._validate_create(entry)
        store.rows(self.MODULE).append(entry)
        self._after_create(entry)
        return entry

    def _normalize_created(self, entry: dict[str, Any]) -> None:
        """把登记值收敛成业务口径（数字、日期、枚举），子类按需覆写。"""

    def _validate_create(self, entry: dict[str, Any]) -> None:
        """登记前的业务校验，抛 FieldError 表示拒绝。"""

    def _validate_update(self, entry: dict[str, Any], fields: tuple[str, ...]) -> None:
        """补录字段时的业务校验，抛 FieldError 表示拒绝。"""

    def _after_create(self, entry: dict[str, Any]) -> None:
        """登记成功后对其它模块的写入。"""

    # ------------------------------------------------------------------
    # 补录字段
    # ------------------------------------------------------------------
    def update_entry(
        self,
        entry_id: int,
        values: dict[str, Any],
        *,
        request_key: str | None = None,
        expected_version: int | None = None,
    ) -> tuple[dict[str, Any] | None, str]:
        """补录尚未填写的业务字段；状态只能通过动作流转，不能在这里改。"""
        try:
            with store.edit(*self.transaction_modules()):
                if request_key:
                    replay = self._replay(request_key, "补录字段", entry_id)
                    if replay is not None:
                        return replay
                entry = store.find(self.MODULE, entry_id)
                if entry is None:
                    raise _Reject(f"{self.ENTITY} {entry_id} 不存在或已归档")
                self._check_version(entry, expected_version)
                unknown = [field for field in values if field not in self.LIST_FIELDS]
                if unknown:
                    raise _Reject(f"字段不属于{self.ENTITY}：{'、'.join(unknown)}")
                fields = tuple(field for field in values if field in self.LIST_FIELDS)
                blocked = [field for field in fields if field in self.SYSTEM_FIELDS]
                if blocked:
                    raise _Reject(f"字段由业务动作计算，不能人工补录：{'、'.join(blocked)}")
                if not fields:
                    raise _Reject("没有可补录的字段")
                for field in fields:
                    entry[field] = values[field]
                self._normalize_created(entry)
                self._check_links(entry)
                self._check_unique(entry, entry_id)
                self._validate_update(entry, fields)
                entry["_version"] = int(entry.get("_version", 1)) + 1
                trace = list(entry.get("_trace") or [])
                trace.append({"action": "补录字段", "from": entry["status"], "to": entry["status"]})
                entry["_trace"] = trace[-20:]
                message = f"{self.ENTITY}已补录{'、'.join(fields)}"
                if request_key:
                    store.save_receipt(
                        request_key, self.MODULE, entry_id, "补录字段",
                        {"entry": entry, "message": message},
                    )
                return entry, message
        except (_Reject, FieldError) as exc:
            return None, str(exc)

    # ------------------------------------------------------------------
    # 动作
    # ------------------------------------------------------------------
    def run_action(
        self,
        entry_id: int,
        action: str,
        *,
        request_key: str | None = None,
        expected_version: int | None = None,
    ) -> tuple[dict[str, Any] | None, str]:
        try:
            with store.edit(*self.transaction_modules()):
                if request_key:
                    replay = self._replay(request_key, action, entry_id)
                    if replay is not None:
                        return replay
                entry = store.find(self.MODULE, entry_id)
                if entry is None:
                    raise _Reject(f"{self.ENTITY} {entry_id} 不存在或已归档")
                if action not in self.ACTION_RULES:
                    raise _Reject(f"动作「{action}」不属于{self.ENTITY}可执行范围")
                self._check_version(entry, expected_version)
                sources, target = self._transition(action)
                current = entry.get("status")
                if sources and current not in sources:
                    raise _Reject(
                        f"{self.ENTITY}当前为「{current}」，"
                        f"只有处于{'、'.join(sources)}时才能{action}"
                    )
                self._before_action(entry, action)
                entry["status"] = target
                entry["pending"] = target not in self.TERMINAL_STATUSES
                entry["abnormal"] = action in self.NEGATIVE_ACTIONS
                self._apply_action(entry, action)
                self._after_action(entry, action)
                entry["_version"] = int(entry.get("_version", 1)) + 1
                trace = list(entry.get("_trace") or [])
                trace.append({"action": action, "from": current, "to": target})
                entry["_trace"] = trace[-20:]
                message = f"{self.ENTITY}已{action}"
                if request_key:
                    store.save_receipt(
                        request_key, self.MODULE, entry_id, action,
                        {"entry": entry, "message": message},
                    )
                return entry, message
        except (_Reject, FieldError) as exc:
            return None, str(exc)

    def _transition(self, action: str) -> tuple[tuple[str, ...], str]:
        if action in self.TRANSITIONS:
            return self.TRANSITIONS[action]
        return (), self.ACTION_RULES[action]

    def _before_action(self, entry: dict[str, Any], action: str) -> None:
        """动作前置条件，抛 FieldError 表示拒绝。"""

    def _apply_action(self, entry: dict[str, Any], action: str) -> None:
        """动作对本记录自身字段的改写。"""

    def _after_action(self, entry: dict[str, Any], action: str) -> None:
        """动作成功后对其它模块的写入。"""

    # ------------------------------------------------------------------
    # 通用校验
    # ------------------------------------------------------------------
    def _check_version(self, entry: dict[str, Any], expected_version: int | None) -> None:
        if expected_version is None:
            return
        if int(expected_version) != int(entry.get("_version", 1)):
            raise _Reject(
                f"{self.ENTITY}已被他人更新到第 {entry.get('_version')} 版，"
                "请重新读取后再操作"
            )

    def _check_links(self, values: dict[str, Any]) -> None:
        for field, source in self.LINK_FIELDS.items():
            code = str(values.get(field) or "").strip()
            if not code:
                continue
            if find_by(source, self._link_key(source), code) is None:
                raise _Reject(f"{field}「{code}」在{source}台账中不存在")

    @staticmethod
    def _link_key(source: str) -> str:
        return {
            "expo": "展会编号",
            "booth": "展位编号",
            "contractor": "搭建商编号",
            "drawing": "图纸编号",
        }.get(source, "编号")

    def _check_unique(self, values: dict[str, Any], current_id: int | None) -> None:
        rows = store.rows(self.MODULE)
        for field in self.UNIQUE_FIELDS:
            code = str(values.get(field) or "").strip()
            if not code:
                continue
            for row in rows:
                if row.get("id") != current_id and str(row.get(field) or "") == code:
                    raise _Reject(f"{field}「{code}」已存在，不能重复登记")
        for fields in self.UNIQUE_TOGETHER:
            keys = [str(values.get(field) or "").strip() for field in fields]
            if not all(keys):
                continue
            for row in rows:
                if row.get("id") == current_id:
                    continue
                if [str(row.get(field) or "").strip() for field in fields] == keys:
                    raise _Reject(
                        f"{'、'.join(fields)}组合「{'/'.join(keys)}」已存在，不能重复登记"
                    )

    def _replay(self, request_key: str, action: str, entry_id: int | None):
        cached = store.receipt(request_key)
        if cached is None:
            return None
        if cached["module"] != self.MODULE or cached["action"] != action or (
            entry_id is not None and cached["entry_id"] != entry_id
        ):
            raise _Reject(f"请求号 {request_key} 已用于其它操作，不能复用")
        payload = cached["payload"]
        return payload["entry"], f"{payload['message']}（重复请求，按原回执返回）"

    # ------------------------------------------------------------------
    # 业务快照
    # ------------------------------------------------------------------
    def domain_snapshot(self) -> dict[str, Any]:
        """返回本模块的状态统计与业务对象，供其它模块与运营概览读取。"""
        rows = store.rows(self.MODULE)
        by_status = {
            status: sum(1 for row in rows if row.get("status") == status)
            for status in self.STATUS_ORDER
        }
        snapshot = {
            "module": self.MODULE,
            "entity": self.ENTITY,
            "artifact": f"{self.ENTITY}状态记录",
            "count": len(rows),
            "by_status": by_status,
            "abnormal": sum(1 for row in rows if row.get("abnormal")),
            "pending": sum(1 for row in rows if row.get("pending")),
        }
        snapshot.update(self._snapshot_extra(rows))
        return snapshot

    def _snapshot_extra(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {}
