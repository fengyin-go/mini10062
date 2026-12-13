"""通用接口契约；模块字段由领域服务持有，不再为每个模块复制一份模型类。"""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PageResult(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int = 1
    size: int = 20


class ActionResult(BaseModel):
    ok: bool
    message: str
    entry: dict[str, Any] | None = None


class EntryPayload(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)
    remark: str | None = None
    # 同一个请求号重放时返回原回执，不会重复登记。
    request_key: str | None = None
    # 补录字段时用于乐观并发校验。
    expected_version: int | None = None


class ActionPayload(BaseModel):
    action: str
    remark: str | None = None
    # 幂等键：断线重投时用原请求号取回执。
    request_key: str | None = None
    # 乐观并发：与记录当前版本不一致时拒绝，避免覆盖他人刚提交的结论。
    expected_version: int | None = None
