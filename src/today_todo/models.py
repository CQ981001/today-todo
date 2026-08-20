from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import Enum


class TaskStatus(str, Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    CARRIED = "carried"


@dataclass(frozen=True, slots=True)
class Task:
    id: str
    work_date: date
    title: str
    status: TaskStatus
    source_task_id: str | None
    sort_order: int
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


@dataclass(frozen=True, slots=True)
class DayStats:
    completed: int
    active_total: int
    carried: int

    @property
    def percentage(self) -> int:
        if self.active_total == 0:
            return 0
        return round(self.completed / self.active_total * 100)
