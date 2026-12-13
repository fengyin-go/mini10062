"""持久化层：模块台账、跨模块写事务与请求回执。

一个业务动作经常要同时改写多个模块（例如会审通过既改会审单，也改图纸版本，
还可能作废同展位的旧版本）。`edit()` 因此接受多个模块名，在同一个
`BEGIN IMMEDIATE` 事务里读取、写回，保证「要么都生效，要么都不生效」。
"""

from contextlib import closing, contextmanager
from contextvars import ContextVar
import json
import os
from pathlib import Path
import sqlite3

from app.seed import SEED_ROWS


class Store:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path or os.environ.get("WORKBENCH_DB", "runtime/workbench.sqlite3"))
        self.active: ContextVar[tuple | None] = ContextVar("workbench_transaction", default=None)
        self.prepare()

    def prepare(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS modules (name TEXT PRIMARY KEY, records TEXT NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS receipts ("
                "request_key TEXT PRIMARY KEY, module TEXT NOT NULL, entry_id INTEGER,"
                " action TEXT NOT NULL, payload TEXT NOT NULL)"
            )
            db.executemany(
                "INSERT OR IGNORE INTO modules VALUES (?,?)",
                [
                    (name, json.dumps(rows, ensure_ascii=False))
                    for name, rows in SEED_ROWS.items()
                ],
            )

    def reopen(self, path: str | Path) -> None:
        """切换到另一个库文件并重建表结构，供测试与本地重置使用。"""
        self.path = Path(path)
        self.prepare()

    def reset(self) -> None:
        """清空全部台账与回执并重新写入示例数据。"""
        with closing(self.connect()) as db, db:
            db.execute("DELETE FROM modules")
            db.execute("DELETE FROM receipts")
            db.executemany(
                "INSERT INTO modules VALUES (?,?)",
                [
                    (name, json.dumps(rows, ensure_ascii=False))
                    for name, rows in SEED_ROWS.items()
                ],
            )

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    @contextmanager
    def edit(self, *modules: str):
        """在一个事务里锁定并写回若干模块台账。"""
        names = tuple(dict.fromkeys(modules))
        if not names:
            raise ValueError("写事务至少要指定一个模块")
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            records = {name: self.read(db, name) for name in names}
            token = self.active.set((db, records))
            try:
                yield records
                for name in names:
                    db.execute(
                        "UPDATE modules SET records=? WHERE name=?",
                        (json.dumps(records[name], ensure_ascii=False), name),
                    )
            finally:
                self.active.reset(token)

    @staticmethod
    def read(db, module):
        row = db.execute(
            "SELECT records FROM modules WHERE name=?", (module,)
        ).fetchone()
        return json.loads(row[0]) if row else []

    def module_names(self):
        return sorted(SEED_ROWS)

    def rows(self, module):
        active = self.active.get()
        if active:
            db, records = active
            if module in records:
                return records[module]
            return self.read(db, module)
        with closing(self.connect()) as db:
            return self.read(db, module)

    def find(self, module, entry_id):
        return next((row for row in self.rows(module) if row["id"] == entry_id), None)

    # ------------------------------------------------------------------
    # 请求回执：同一个请求号重放时直接返回原回执，不再重复执行写操作。
    # ------------------------------------------------------------------
    def receipt(self, request_key: str):
        active = self.active.get()
        if active:
            db, _ = active
            row = db.execute(
                "SELECT module, entry_id, action, payload FROM receipts WHERE request_key=?",
                (request_key,),
            ).fetchone()
        else:
            with closing(self.connect()) as db:
                row = db.execute(
                    "SELECT module, entry_id, action, payload FROM receipts WHERE request_key=?",
                    (request_key,),
                ).fetchone()
        if not row:
            return None
        return {
            "module": row[0],
            "entry_id": row[1],
            "action": row[2],
            "payload": json.loads(row[3]),
        }

    def save_receipt(self, request_key: str, module: str, entry_id, action: str, payload) -> None:
        active = self.active.get()
        if not active:
            raise RuntimeError("回执必须和业务写入在同一个事务里落库")
        db, _ = active
        db.execute(
            "INSERT OR REPLACE INTO receipts VALUES (?,?,?,?,?)",
            (request_key, module, entry_id, action, json.dumps(payload, ensure_ascii=False)),
        )

    def overview(self):
        with closing(self.connect()) as db:
            modules = []
            for key, encoded in db.execute(
                "SELECT name, records FROM modules ORDER BY name"
            ):
                if key not in SEED_ROWS:
                    continue
                rows = json.loads(encoded)
                modules.append(
                    dict(
                        name=key,
                        created=len(rows),
                        pending=sum(bool(r.get("pending")) for r in rows),
                        abnormal=sum(bool(r.get("abnormal")) for r in rows),
                    )
                )
        cards = [{"label": "业务模块", "value": len(modules)}]
        for field, label in [
            ("created", "记录总数"),
            ("pending", "待处理"),
            ("abnormal", "异常量"),
        ]:
            cards.append({"label": label, "value": sum(row[field] for row in modules)})
        return {"cards": cards, "modules": modules}


store = Store()
