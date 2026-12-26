import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import manage_skill_dates as dates


class ManageSkillDatesTests(unittest.TestCase):
    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.root = Path(temp_dir.name).resolve()
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.root)
        patcher = mock.patch.object(dates, "find_repo_root", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def write_skill(self, name, frontmatter, body="\n# Title\n"):
        path = self.root / "skills" / name / "SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_text(f"---\n{frontmatter}\n---\n{body}", encoding="utf-8")
        return path

    def run_quietly(self, function, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = function(*args)
        return result, output.getvalue()

    def test_list_sorts_quoted_and_unquoted_dates_together(self):
        self.write_skill("older", "name: older\ndate_added: 2026-01-05")
        self.write_skill("newer", "name: newer\ndate_added: '2026-02-01'")
        self.write_skill("undated", "name: undated")

        _, output = self.run_quietly(dates.list_skills)

        self.assertLess(output.index("2026-02-01"), output.index("2026-01-05"))
        self.assertIn("Coverage: 2/3", output)

    def test_update_keeps_the_body_when_a_value_contains_the_delimiter(self):
        body = "\n# Title\n\n---\n\nText\n"
        path = self.write_skill("dashes", "name: dashes\ndescription: before --- after\nrisk: safe", body)

        updated, _ = self.run_quietly(dates.update_skill_date, "dashes", "2026-03-04")

        self.assertTrue(updated)
        metadata, rest = dates.parse_frontmatter(path.read_text(encoding="utf-8"))
        self.assertEqual(metadata, {
            "name": "dashes", "description": "before --- after", "risk": "safe", "date_added": "2026-03-04",
        })
        self.assertEqual(rest, "\n" + body)

    def test_impossible_dates_are_refused(self):
        path = self.write_skill("skill", "name: skill")
        before = path.read_text(encoding="utf-8")

        for value in ("2026-02-30", "2026-13-01", "2026-1-1", "today"):
            for function, args in (
                (dates.update_skill_date, ("skill", value)),
                (dates.add_missing_dates, (value,)),
                (dates.add_all_dates, (value,)),
            ):
                self.assertFalse(self.run_quietly(function, *args)[0], value)
        self.assertEqual(path.read_text(encoding="utf-8"), before)


if __name__ == "__main__":
    unittest.main()
