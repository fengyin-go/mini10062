"""跨模块业务查询与取值校验。

各模块服务只写自己的状态机与裁决，跨模块的「读别人台账」统一从这里取，
避免同一个判断在多个服务里各写一遍而出现口径分叉。
"""

from __future__ import annotations

from datetime import date
from typing import Any

from app.store import store


class FieldError(ValueError):
    """字段取值不满足业务口径。"""


def rows_of(module: str) -> list[dict[str, Any]]:
    return list(store.rows(module))


def live_rows(module: str) -> list[dict[str, Any]]:
    """事务内的可写台账：返回底层列表，追加或改写会随事务一起提交。"""
    return store.rows(module)


def find_by(module: str, field: str, value: Any) -> dict[str, Any] | None:
    if value in (None, ""):
        return None
    for row in store.rows(module):
        if str(row.get(field, "")) == str(value):
            return row
    return None


def booth_of(code: Any) -> dict[str, Any] | None:
    return find_by("booth", "展位编号", code)


def expo_of(code: Any) -> dict[str, Any] | None:
    return find_by("expo", "展会编号", code)


def contractor_of(code: Any) -> dict[str, Any] | None:
    return find_by("contractor", "搭建商编号", code)


def approved_drawings(booth_code: Any) -> list[dict[str, Any]]:
    return [
        row for row in rows_of("drawing")
        if row.get("展位编号") == booth_code and row.get("status") == "已通过"
    ]


def open_safety_rectifications(booth_code: Any) -> list[dict[str, Any]]:
    return [
        row for row in rows_of("safety")
        if row.get("展位编号") == booth_code and row.get("status") == "需整改"
    ]


def open_accept_rectifications(booth_code: Any) -> list[dict[str, Any]]:
    return [
        row for row in rows_of("accept")
        if row.get("展位编号") == booth_code and row.get("status") == "需整改"
    ]


def on_site_entries(booth_code: Any) -> list[dict[str, Any]]:
    return [
        row for row in rows_of("entry")
        if row.get("展位编号") == booth_code and row.get("status") == "已进场"
    ]


def text_of(row: dict[str, Any] | None, field: str) -> str:
    if not row:
        return ""
    return str(row.get(field) or "").strip()


def require_text(value: Any, label: str) -> str:
    text = str(value or "").strip()
    if not text:
        raise FieldError(f"{label}不能为空")
    return text


def require_number(value: Any, label: str, *, minimum: float = 0.0) -> float:
    try:
        number = float(str(value).strip())
    except (TypeError, ValueError):
        raise FieldError(f"{label}必须是数字，当前为「{value}」") from None
    if number < minimum:
        raise FieldError(f"{label}不能小于 {minimum:g}，当前为 {number:g}")
    return number


def require_integer(value: Any, label: str, *, minimum: int = 0) -> int:
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        raise FieldError(f"{label}必须是整数，当前为「{value}」") from None
    if number < minimum:
        raise FieldError(f"{label}不能小于 {minimum}，当前为 {number}")
    return number


def require_date(value: Any, label: str) -> date:
    text = str(value or "").strip()
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise FieldError(f"{label}必须是 YYYY-MM-DD 日期，当前为「{value}」") from None


def require_choice(value: Any, label: str, allowed: tuple[str, ...]) -> str:
    text = str(value or "").strip()
    if text not in allowed:
        raise FieldError(f"{label}只能取 {'、'.join(allowed)}，当前为「{value}」")
    return text


def next_id(module: str) -> int:
    return max((int(row.get("id", 0)) for row in store.rows(module)), default=0) + 1


def linked_code(entry: dict[str, Any], field: str) -> str:
    return str(entry.get(field) or "").strip()
