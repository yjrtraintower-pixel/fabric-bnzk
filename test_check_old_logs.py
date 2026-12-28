import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fabric.api import hide

from fabric_bnzk import tasks
from fabric_bnzk.tasks import helper_tasks


class CheckOldLogsTests(unittest.TestCase):
    def test_public_web_task(self):
        self.assertIn("check_old_logs", tasks.__all__)
        self.assertEqual(tasks.check_old_logs.roles, ["web"])

    @patch.object(helper_tasks, "run")
    def test_invalid_age_stops_before_running_a_command(self, run):
        for days in ("", "0", "-1", "1.5", "30 days"):
            with self.subTest(days=days), hide("aborts"), self.assertRaises(SystemExit):
                tasks.check_old_logs(days)
        run.assert_not_called()

    @patch.object(helper_tasks, "puts")
    @patch.object(helper_tasks, "run")
    def test_only_report_a_clean_check_on_success(self, run, puts):
        run.return_value.__bool__.return_value = False
        run.return_value.succeeded = False
        tasks.check_old_logs(1)
        puts.assert_not_called()
        run.return_value.succeeded = True
        tasks.check_old_logs(1)
        puts.assert_called_once_with("No old log files found.")

    @unittest.skipUnless(
        shutil.which("sh") and shutil.which("find"), "needs sh and find"
    )
    @patch.object(helper_tasks, "run")
    def test_lists_only_old_files_in_log_directories(self, run):
        tasks.check_old_logs("30")
        command = run.call_args[0][0]
        with tempfile.TemporaryDirectory(prefix="log check ") as tmp:
            home = Path(tmp)
            now = time.time()
            files = {
                "nginx/logs/archive/access.log.1.gz": 30,
                "nginx/logs/access.log": 29.5,
                "supervisor/logs/site error.log": 40,
                "other/logs/ignore.log": 90,
            }
            for name, days in files.items():
                path = home / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("private log contents")
                stamp = now - days * 86400
                os.utime(path, (stamp, stamp))

            def listed():
                return subprocess.check_output(
                    ["sh", "-c", "HOME=.; " + command],
                    cwd=home,
                    text=True,
                ).splitlines()

            self.assertCountEqual(
                listed(),
                [
                    "./nginx/logs/archive/access.log.1.gz",
                    "./supervisor/logs/site error.log",
                ],
            )
            (home / "nginx").rename(home / "disabled")
            self.assertEqual(listed(), ["./supervisor/logs/site error.log"])
            self.assertEqual(
                (home / "supervisor/logs/site error.log").read_text(),
                "private log contents",
            )
            (home / "supervisor").rename(home / "also disabled")
            self.assertEqual(listed(), ["No log directories found."])
