from __future__ import annotations

import os
import sqlite3
import uuid
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Self

from .models import DayStats, Task, TaskStatus

SCHEMA_VERSION = 1
MAX_TITLE_LENGTH = 500


def default_database_path() -> Path:
    """Return the per-user database location without requiring Qt."""
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        base = Path(os.environ["LOCALAPPDATA"])
    else:
        base = Path.home() / ".local" / "share"
    return base / "TodayTodo" / "data.db"


class TaskRepository:
    """SQLite-backed task store.

    The connection is intentionally owned by the UI thread. Daily rollover is
    guarded by one immediate transaction and a source/date unique constraint.
    """

    def __init__(
        self,
        database_path: str | Path,
        *,
        now_provider: Callable[[], datetime] | None = None,
    ) -> None:
        self.path = Path(database_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._now_provider = now_provider or (lambda: datetime.now().astimezone())
        self._connection = sqlite3.connect(
            self.path,
            isolation_level=None,
            timeout=5,
        )
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.execute("PRAGMA busy_timeout = 5000")
        self._connection.execute("PRAGMA journal_mode = WAL")
        self._initialize_schema()

    def _initialize_schema(self) -> None:
        version = int(self._connection.execute("PRAGMA user_version").fetchone()[0])
        if version > SCHEMA_VERSION:
            raise RuntimeError(
                f"数据库版本 {version} 高于应用支持的版本 {SCHEMA_VERSION}。"
            )
        if version == SCHEMA_VERSION:
            return

        self._connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                work_date TEXT NOT NULL,
                title TEXT NOT NULL CHECK(length(trim(title)) BETWEEN 1 AND 500),
                status TEXT NOT NULL CHECK(status IN ('pending', 'completed', 'carried')),
                source_task_id TEXT REFERENCES tasks(id) ON DELETE SET NULL,
                sort_order INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                completed_at TEXT,
                UNIQUE(source_task_id, work_date)
            );

            CREATE INDEX IF NOT EXISTS idx_tasks_work_date
                ON tasks(work_date, status, sort_order);

            PRAGMA user_version = 1;
            """
        )

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def add_task(self, work_date: date, title: str) -> Task:
        clean_title = self._validate_title(title)
        now = self._now()
        task_id = str(uuid.uuid4())
        with self._transaction():
            sort_order = self._next_sort_order(work_date)
            self._connection.execute(
                """
                INSERT INTO tasks (
                    id, work_date, title, status, source_task_id, sort_order,
                    created_at, updated_at, completed_at
                ) VALUES (?, ?, ?, 'pending', NULL, ?, ?, ?, NULL)
                """,
                (
                    task_id,
                    work_date.isoformat(),
                    clean_title,
                    sort_order,
                    now.isoformat(),
                    now.isoformat(),
                ),
            )
        return self.get_task(task_id)

    def get_task(self, task_id: str) -> Task:
        row = self._connection.execute(
            "SELECT * FROM tasks WHERE id = ?", (task_id,)
        ).fetchone()
        if row is None:
            raise KeyError(task_id)
        return self._task_from_row(row)

    def list_tasks(self, work_date: date) -> list[Task]:
        rows = self._connection.execute(
            """
            SELECT * FROM tasks
            WHERE work_date = ?
            ORDER BY
                CASE status
                    WHEN 'pending' THEN 0
                    WHEN 'carried' THEN 1
                    ELSE 2
                END,
                sort_order,
                created_at
            """,
            (work_date.isoformat(),),
        ).fetchall()
        return [self._task_from_row(row) for row in rows]

    def update_title(self, task_id: str, title: str) -> Task:
        clean_title = self._validate_title(title)
        cursor = self._connection.execute(
            "UPDATE tasks SET title = ?, updated_at = ? WHERE id = ?",
            (clean_title, self._now().isoformat(), task_id),
        )
        if cursor.rowcount == 0:
            raise KeyError(task_id)
        return self.get_task(task_id)

    def set_completed(self, task_id: str, completed: bool) -> Task:
        current = self.get_task(task_id)
        if current.status is TaskStatus.CARRIED:
            raise ValueError("已延续的历史任务不能更改完成状态。")

        now = self._now().isoformat()
        status = TaskStatus.COMPLETED if completed else TaskStatus.PENDING
        completed_at = now if completed else None
        self._connection.execute(
            """
            UPDATE tasks
            SET status = ?, completed_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (status.value, completed_at, now, task_id),
        )
        return self.get_task(task_id)

    def delete_task(self, task_id: str) -> Task:
        task = self.get_task(task_id)
        self._connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        return task

    def restore_task(self, task: Task) -> Task:
        self._connection.execute(
            """
            INSERT INTO tasks (
                id, work_date, title, status, source_task_id, sort_order,
                created_at, updated_at, completed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                task.id,
                task.work_date.isoformat(),
                task.title,
                task.status.value,
                task.source_task_id,
                task.sort_order,
                task.created_at.isoformat(),
                task.updated_at.isoformat(),
                task.completed_at.isoformat() if task.completed_at else None,
            ),
        )
        return self.get_task(task.id)

    def stats_for_date(self, work_date: date) -> DayStats:
        counts = {
            row["status"]: int(row["count"])
            for row in self._connection.execute(
                """
                SELECT status, COUNT(*) AS count
                FROM tasks
                WHERE work_date = ?
                GROUP BY status
                """,
                (work_date.isoformat(),),
            ).fetchall()
        }
        completed = counts.get(TaskStatus.COMPLETED.value, 0)
        pending = counts.get(TaskStatus.PENDING.value, 0)
        return DayStats(
            completed=completed,
            active_total=completed + pending,
            carried=counts.get(TaskStatus.CARRIED.value, 0),
        )

    def dates_with_tasks(self) -> list[date]:
        rows = self._connection.execute(
            "SELECT DISTINCT work_date FROM tasks ORDER BY work_date DESC"
        ).fetchall()
        return [date.fromisoformat(row["work_date"]) for row in rows]

    def rollover_to(self, today: date) -> int:
        """Carry the latest day's pending tasks into *today* exactly once."""
        now = self._now().isoformat()
        inserted = 0
        with self._transaction():
            source_row = self._connection.execute(
                """
                SELECT MAX(work_date) AS work_date
                FROM tasks
                WHERE work_date < ? AND status = 'pending'
                """,
                (today.isoformat(),),
            ).fetchone()
            source_date = source_row["work_date"] if source_row else None
            if source_date is None:
                return 0

            source_tasks = self._connection.execute(
                """
                SELECT * FROM tasks
                WHERE work_date = ? AND status = 'pending'
                ORDER BY sort_order, created_at
                """,
                (source_date,),
            ).fetchall()
            next_order = self._next_sort_order(today)

            for offset, source in enumerate(source_tasks):
                destination_id = str(uuid.uuid4())
                cursor = self._connection.execute(
                    """
                    INSERT OR IGNORE INTO tasks (
                        id, work_date, title, status, source_task_id, sort_order,
                        created_at, updated_at, completed_at
                    ) VALUES (?, ?, ?, 'pending', ?, ?, ?, ?, NULL)
                    """,
                    (
                        destination_id,
                        today.isoformat(),
                        source["title"],
                        source["id"],
                        next_order + offset,
                        now,
                        now,
                    ),
                )
                if cursor.rowcount:
                    inserted += 1
                self._connection.execute(
                    """
                    UPDATE tasks
                    SET status = 'carried', updated_at = ?
                    WHERE id = ? AND status = 'pending'
                    """,
                    (now, source["id"]),
                )
        return inserted

    def _next_sort_order(self, work_date: date) -> int:
        row = self._connection.execute(
            "SELECT COALESCE(MAX(sort_order), -1) + 1 AS next_order "
            "FROM tasks WHERE work_date = ?",
            (work_date.isoformat(),),
        ).fetchone()
        return int(row["next_order"])

    def _now(self) -> datetime:
        return self._now_provider()

    @staticmethod
    def _validate_title(title: str) -> str:
        clean_title = " ".join(title.strip().splitlines())
        if not clean_title:
            raise ValueError("待办内容不能为空。")
        if len(clean_title) > MAX_TITLE_LENGTH:
            raise ValueError(f"待办内容不能超过 {MAX_TITLE_LENGTH} 个字符。")
        return clean_title

    @staticmethod
    def _task_from_row(row: sqlite3.Row) -> Task:
        return Task(
            id=row["id"],
            work_date=date.fromisoformat(row["work_date"]),
            title=row["title"],
            status=TaskStatus(row["status"]),
            source_task_id=row["source_task_id"],
            sort_order=int(row["sort_order"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
            completed_at=(
                datetime.fromisoformat(row["completed_at"])
                if row["completed_at"]
                else None
            ),
        )

    class _Transaction:
        def __init__(self, connection: sqlite3.Connection) -> None:
            self.connection = connection

        def __enter__(self) -> None:
            self.connection.execute("BEGIN IMMEDIATE")

        def __exit__(self, exc_type: object, *_: object) -> bool:
            if exc_type is None:
                self.connection.commit()
            else:
                self.connection.rollback()
            return False

    def _transaction(self) -> _Transaction:
        return self._Transaction(self._connection)
