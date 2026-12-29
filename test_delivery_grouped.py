"""CLI regressions on invented CSV inputs only."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


CODE = Path(__file__).with_name("grouped_preview.py").read_text(encoding="utf-8")


class GroupedPreview(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.dest = self.root / "finished" / "report.zip"

    def put(self, name, text):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(text.encode("utf-8"))
        return path

    def call(self, *keys, root=None):
        r = subprocess.run([sys.executable, "-I", "-c", CODE, str(root or self.root),
                            str(self.dest), *keys], capture_output=True, check=True, timeout=8)
        self.assertEqual(r.stderr, b"")
        self.assertLess(len(r.stdout), 3200)
        self.assertEqual(len(r.stdout.splitlines()), 1)
        return json.loads(r.stdout)

    def test_exact_and_signed(self):
        self.put("records/input.CSV", "\ufeff# comment\r\n  # metadata\r\nzone,code,amount,days,note\r\n"
                 '01,"N,S",10.04,-3,first\r\n1,A,-10.14,0,second\r\n'
                 '01,"N,S",+0.10,1,third\r\n')
        data = self.call("code", "zone")
        self.assertEqual(data, {"source": "records/input.CSV", "keys": ["code", "zone"], "rows": 3,
                               "totals": {"amount": "0.00", "days": "-2"}, "groups": [
                                   {"id": ["N,S", "01"], "sums": {"amount": "10.14", "days": "-2"}},
                                   {"id": ["A", "1"], "sums": {"amount": "-10.14", "days": "0"}}]})

    def test_late_nonnumeric_field_removed_from_every_group(self):
        self.put("input.csv", "id,v,mixed,empty\na,1.2e-3,42,4\nb,0,missing,\na,-.0002,31,5\n")
        data = self.call("id")
        self.assertEqual(data["totals"], {"v": "0.0010"})
        self.assertEqual([g["sums"] for g in data["groups"]], [{"v":"0.0010"}, {"v":"0"}])

    def test_different_csv_headers_and_exclusions(self):
        for folder in ("tests", "test", "Verifier", "output", "out", "finished", ".git", "inputs/.hidden"):
            self.put(folder + "/noise.csv", "key,n\nA,999\n")
        self.put("other.csv", "local,value\na,10\n")
        self.put(".extra.csv", "key,n\nB,111\n")
        self.put("input.csv", "key,n\n00,0\n")
        self.assertEqual(self.call("key")["totals"], {"n":"0"})

    def test_ambiguous_input(self):
        self.put("a.csv", "key,n\nA,1\n")
        self.put("inner/b.csv", "key,n\nA,3\n")
        self.assertEqual(self.call("key"), {})

    def test_missing_invalid_and_duplicate_keys(self):
        self.put("a.csv", "key,n\nA,1\n")
        for keys in ((), ("key","key"), ("k",), ("key","n")):
            self.assertEqual(self.call(*keys), {})
        self.assertEqual(self.call("key", root=self.root.anchor), {})

    def test_malformed_inputs(self):
        for data in ("k,v\n", "k,v\n,2\n", "k,v\nA,1\nx\n", "k,v\nA,NaN\n",
                     "k,v,v\na,3,4\n", "k,v\nx,1e999\n", 'k,v\n"bad,3\n',
                     "k,v\nA,1\n\nB,2\n", "k,v\nA,\0\n"):
            with self.subTest(data=data):
                self.put("input.csv", data)
                self.assertEqual(self.call("k"), {})

    def test_limits_are_all_or_nothing(self):
        self.put("a.csv", "group,v\n" + "".join(f"name-{i:02d},1\n" for i in range(100)))
        self.assertEqual(self.call("group"), {})
        self.put("a.csv", "group,v\n" + "a,1\n" * 10001)
        self.assertEqual(self.call("group"), {})
        self.put("a.csv", "group,v\n" + "x" * (1 << 20))
        self.assertEqual(self.call("group"), {})

    def test_skip_links(self):
        actual = self.put("a.csv", "id,v\nA,1\n")
        try:
            (self.root / "link.csv").symlink_to(actual)
            (self.root / "nested").symlink_to(self.root, target_is_directory=True)
        except OSError:
            self.skipTest("Cannot create a symbolic link on this platform")
        self.assertEqual(self.call("id")["totals"], {"v":"1"})
        self.assertEqual(self.call("id", root=self.root / "nested"), {})


if __name__ == "__main__":
    unittest.main()
