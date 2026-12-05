"""Durable module records; a write transaction holds its snapshot through validation."""

from contextlib import closing, contextmanager
from contextvars import ContextVar
import json
import os
from pathlib import Path
import sqlite3

from app.seed import SEED_ISSUANCES, SEED_ROWS


class Store:
    def __init__(self):
        self.path = Path(os.environ.get("WORKBENCH_DB", "runtime/workbench.sqlite3"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.active = ContextVar("workbench_transaction", default=None)
        with closing(self.connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS modules (name TEXT PRIMARY KEY, records TEXT NOT NULL)"
            )
            db.executemany(
                "INSERT OR IGNORE INTO modules VALUES (?,?)",
                [
                    (name, json.dumps(rows, ensure_ascii=False))
                    for name, rows in SEED_ROWS.items()
                ],
            )
            # 馆际保证清单签发档：签出时归档的快照独立于模块记录，查回不随列表状态变动。
            db.execute(
                "CREATE TABLE IF NOT EXISTS issuance_archives "
                "(file_no TEXT PRIMARY KEY, payload TEXT NOT NULL)"
            )
            db.executemany(
                "INSERT OR IGNORE INTO issuance_archives VALUES (?,?)",
                [
                    (row["签发档号"], json.dumps(row, ensure_ascii=False))
                    for row in SEED_ISSUANCES
                ],
            )

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    @contextmanager
    def edit(self, module):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            records = self.read(db, module)
            token = self.active.set((db, module, records))
            try:
                yield
                db.execute(
                    "UPDATE modules SET records=? WHERE name=?",
                    (json.dumps(records, ensure_ascii=False), module),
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
            db, current, records = active
            return records if module == current else self.read(db, module)
        with closing(self.connect()) as db:
            return self.read(db, module)

    def find(self, module, entry_id):
        return next((row for row in self.rows(module) if row["id"] == entry_id), None)

    # ── 馆际保证清单签发档 ─────────────────────────────────────────

    def _query(self, sql, args=()):
        """有活动写事务时复用同一连接，保证归档与模块更新同生共死。"""
        active = self.active.get()
        if active:
            return active[0].execute(sql, args).fetchall()
        with closing(self.connect()) as db:
            return db.execute(sql, args).fetchall()

    def archive_issuance(self, file_no, payload):
        """写入/更新一份签发档快照；在事务内调用时随事务一起提交。"""
        encoded = json.dumps(payload, ensure_ascii=False)
        active = self.active.get()
        if active:
            active[0].execute(
                "INSERT OR REPLACE INTO issuance_archives VALUES (?,?)",
                (file_no, encoded),
            )
            return payload
        with closing(self.connect()) as db, db:
            db.execute(
                "INSERT OR REPLACE INTO issuance_archives VALUES (?,?)",
                (file_no, encoded),
            )
        return payload

    def find_issuance(self, file_no):
        rows = self._query(
            "SELECT payload FROM issuance_archives WHERE file_no=?", (file_no,)
        )
        return json.loads(rows[0][0]) if rows else None

    def list_issuances(self):
        rows = self._query(
            "SELECT payload FROM issuance_archives ORDER BY file_no"
        )
        return [json.loads(row[0]) for row in rows]

    def overview(self):
        with closing(self.connect()) as db:
            modules = []
            for key, encoded in db.execute(
                "SELECT name, records FROM modules ORDER BY name"
            ):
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
