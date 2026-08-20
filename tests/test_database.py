from __future__ import annotations

import tempfile
import unittest
from datetime import UTC, date, datetime
from pathlib import Path

from today_todo.database import MAX_TITLE_LENGTH, TaskRepository
from today_todo.models import TaskStatus

FIXED_NOW = datetime(2026, 8, 19, 9, 30, tzinfo=UTC)


class TaskRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self._temporary_directory.name) / "data.db"
        self.repository = TaskRepository(
            self.database_path,
            now_provider=lambda: FIXED_NOW,
        )

    def tearDown(self) -> None:
        self.repository.close()
        self._temporary_directory.cleanup()

    def test_add_edit_complete_delete_and_restore(self) -> None:
        work_day = date(2026, 8, 19)
        task = self.repository.add_task(work_day, "  整理项目周报  ")
        self.assertEqual(task.title, "整理项目周报")
        self.assertEqual(task.status, TaskStatus.PENDING)

        edited = self.repository.update_title(task.id, "完成项目周报")
        self.assertEqual(edited.title, "完成项目周报")

        completed = self.repository.set_completed(task.id, True)
        self.assertEqual(completed.status, TaskStatus.COMPLETED)
        self.assertEqual(completed.completed_at, FIXED_NOW)

        pending_again = self.repository.set_completed(task.id, False)
        self.assertEqual(pending_again.status, TaskStatus.PENDING)
        self.assertIsNone(pending_again.completed_at)

        deleted = self.repository.delete_task(task.id)
        self.assertEqual(self.repository.list_tasks(work_day), [])
        restored = self.repository.restore_task(deleted)
        self.assertEqual(restored.id, task.id)

    def test_persists_chinese_content_after_reopening(self) -> None:
        work_day = date(2026, 8, 19)
        task = self.repository.add_task(work_day, "与研发团队确认验收标准")
        self.repository.close()

        self.repository = TaskRepository(self.database_path)
        loaded = self.repository.get_task(task.id)
        self.assertEqual(loaded.title, "与研发团队确认验收标准")

    def test_rollover_is_idempotent_and_preserves_completed_tasks(self) -> None:
        source_day = date(2026, 8, 17)
        today = date(2026, 8, 19)
        pending = self.repository.add_task(source_day, "准备客户演示")
        completed = self.repository.add_task(source_day, "发送会议纪要")
        self.repository.set_completed(completed.id, True)

        self.assertEqual(self.repository.rollover_to(today), 1)
        self.assertEqual(self.repository.rollover_to(today), 0)

        destination_tasks = self.repository.list_tasks(today)
        self.assertEqual(len(destination_tasks), 1)
        self.assertEqual(destination_tasks[0].title, pending.title)
        self.assertEqual(destination_tasks[0].source_task_id, pending.id)
        self.assertEqual(
            self.repository.get_task(pending.id).status,
            TaskStatus.CARRIED,
        )
        self.assertEqual(
            self.repository.get_task(completed.id).status,
            TaskStatus.COMPLETED,
        )

    def test_rollover_skips_empty_gap_days_and_can_continue_next_day(self) -> None:
        original_day = date(2026, 8, 12)
        first_open_day = date(2026, 8, 19)
        next_day = date(2026, 8, 20)
        self.repository.add_task(original_day, "复核实验结果")

        self.assertEqual(self.repository.rollover_to(first_open_day), 1)
        first_destination = self.repository.list_tasks(first_open_day)[0]
        self.assertEqual(self.repository.rollover_to(next_day), 1)
        second_destination = self.repository.list_tasks(next_day)[0]

        self.assertEqual(first_destination.id, second_destination.source_task_id)
        self.assertEqual(
            self.repository.dates_with_tasks(),
            [
                next_day,
                first_open_day,
                original_day,
            ],
        )

    def test_stats_exclude_carried_history_from_active_total(self) -> None:
        yesterday = date(2026, 8, 18)
        today = date(2026, 8, 19)
        self.repository.add_task(yesterday, "延续任务")
        self.repository.rollover_to(today)
        finished = self.repository.add_task(today, "已完成任务")
        self.repository.set_completed(finished.id, True)

        yesterday_stats = self.repository.stats_for_date(yesterday)
        today_stats = self.repository.stats_for_date(today)
        self.assertEqual(yesterday_stats.carried, 1)
        self.assertEqual(yesterday_stats.active_total, 0)
        self.assertEqual(today_stats.completed, 1)
        self.assertEqual(today_stats.active_total, 2)
        self.assertEqual(today_stats.percentage, 50)

    def test_title_validation(self) -> None:
        with self.assertRaises(ValueError):
            self.repository.add_task(date(2026, 8, 19), " \n ")
        with self.assertRaises(ValueError):
            self.repository.add_task(
                date(2026, 8, 19),
                "x" * (MAX_TITLE_LENGTH + 1),
            )


if __name__ == "__main__":
    unittest.main()
