"""Synthetic task briefs. These checks do not touch the task filesystem."""

import unittest

from delivery_paths import resolve_brief


def brief(root="/lab/unit", target="/lab/unit/out/report.zip"):
    return (f"You are working in `{root}`. "
            f"Write the final deliverable to `{target}`.")


class DeliveryPathsTest(unittest.TestCase):
    def test_directives_ignore_case_but_paths_do_not(self):
        text = brief().upper().replace(". WRITE", ".\r\nWRITE")
        self.assertEqual(resolve_brief(text, "/"), ("/LAB/UNIT", "/LAB/UNIT/OUT/REPORT.ZIP"))
        self.assertEqual(resolve_brief(text, "/lab"), ("/lab", ""))

    def test_scope_and_repeated_identical_paths(self):
        text = "Read `/lab/old.zip`. " + brief() + "\n" + brief()
        for cwd in ("/", "/lab", "/lab/unit"):
            self.assertEqual(resolve_brief(text, cwd), ("/lab/unit", "/lab/unit/out/report.zip"))

    def test_reject_ambiguous_or_missing_declarations(self):
        for text in (
            brief() + " " + brief("/lab"),
            brief() + " " + brief(target="/lab/unit/other.zip"),
            brief() + " Write the final deliverable to a different path.",
            brief().replace("`", ""),
            brief().replace("Write", "Do not write"),
            brief()[:-1] + " or `/lab/unit/other.zip`.",
            "You are working in `/lab/unit`.",
            "Write the final deliverable to `/lab/unit/out/report.zip`.",
            "",
        ):
            with self.subTest(text=text):
                self.assertEqual(resolve_brief(text, "/lab"), ("/lab", ""))

    def test_unsafe_root_or_workdir(self):
        for path in ("lab/unit", "/labs", "/lab/../unit", "/lab//unit", "/lab/./unit",
                     "//lab/unit", "/lab/foo\\bar", "/lab/\x00", "/lab/$TEMP"):
            with self.subTest(root=path):
                self.assertEqual(resolve_brief(brief(path, path + "/out.zip"), "/lab"), ("/lab", ""))
        self.assertEqual(resolve_brief(brief(), "lab"), ("lab", ""))

    def test_target_must_be_a_zip_inside_the_selected_root(self):
        for path in ("out.zip", "/lab/other.zip", "/lab/unit2/out.zip",
                     "/lab/unit/../out.zip", "/lab/unit/./out.zip", "/lab/unit/.zip",
                     "/lab/unit/out.zip/", "/lab/unit/out.zip.tmp", "/lab/unit/out.zip;id"):
            with self.subTest(target=path):
                self.assertEqual(resolve_brief(brief(target=path), "/lab"), ("/lab", ""))


if __name__ == "__main__":
    unittest.main()
