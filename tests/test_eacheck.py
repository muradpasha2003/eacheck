"""What the report says has to be true.

Two lines in the summary were not: an `allow` rule that matched clean text was listed under
"clean text blocked by", though an allow rule blocks nothing; and the "caught" count was labelled
"correct action" while it included rows where the filter acted with the wrong action.

Run: python3 -m unittest discover -s tests -v
"""

import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import eacheck  # noqa: E402


def run(rules_text, data_text, argv=()):
    with tempfile.TemporaryDirectory() as tmp:
        rules = os.path.join(tmp, "rules.txt")
        data = os.path.join(tmp, "sample.tsv")
        with open(rules, "w", encoding="utf-8") as f:
            f.write(rules_text)
        with open(data, "w", encoding="utf-8") as f:
            f.write(data_text)
        out = io.StringIO()
        with redirect_stdout(out):
            code = eacheck.main(["--rules", rules, "--data", data, *argv])
        return code, out.getvalue()


class Report(unittest.TestCase):
    def test_allow_rule_is_not_reported_as_blocking(self):
        # «تمام» is matched by an allow rule: it is not blocked, so it must not appear.
        code, out = run("allow تمام\nhide غبي\n", "تمام يا باشا\tallow\nانت غبي\thide\n")
        self.assertEqual(code, 0, out)
        self.assertNotIn("clean text blocked by", out)

    def test_a_hide_rule_on_clean_text_is_reported(self):
        code, out = run("hide غبي\n", "الجو غبي النهارده\tallow\n")
        self.assertEqual(code, 1)
        self.assertIn("clean text blocked by: /غبي/ (1)", out)

    def test_wrong_action_is_not_called_correct(self):
        # Labelled review, filter says hide: the filter acted, but not correctly.
        code, out = run("hide غبي\n", "غبي\treview\n")
        self.assertIn("1 wrong action", out)
        self.assertNotIn("caught        1   (correct action)", out)

    def test_precision_and_recall(self):
        rules = "hide غبي\n"
        data = "غبي\t hide\nكلب\t hide\nغبي جدا\t allow\nالجو حر\t allow\n"
        code, out = run(rules, data)
        self.assertIn("precision     0.500", out)
        self.assertIn("recall        0.500", out)
        self.assertEqual(code, 1)

    def test_bad_rule_file_names_the_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = os.path.join(tmp, "rules.txt")
            data = os.path.join(tmp, "sample.tsv")
            with open(rules, "w", encoding="utf-8") as f:
                f.write("hide [unclosed\n")
            with open(data, "w", encoding="utf-8") as f:
                f.write("x\tallow\n")
            with self.assertRaises(SystemExit) as ctx:
                eacheck.main(["--rules", rules, "--data", data])
            self.assertIn("rules.txt:1", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
