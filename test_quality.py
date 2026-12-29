"""Small in-memory regressions for JSON and worksheet content checks."""
import io
import unittest
from zipfile import ZipFile

from package_guard import validate, package
from pathlib import Path
from tempfile import TemporaryDirectory


def book(*rows, strings=None):
    buf = io.BytesIO()
    with ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("_rels/.rels", "<Relationships/>")
        sheets, refs = [], []
        for i, row in enumerate(rows):
            sheets.append(f'<sheet name="S{i}" r:id="r{i}"/>')
            refs.append(f'<Relationship Id="r{i}" Target="worksheets/{i}.xml"/>')
            z.writestr(f"xl/worksheets/{i}.xml", '<worksheet xmlns="urn:sheet">'
                       f'<sheetData><row>{row}</row></sheetData></worksheet>')
        if strings is not None:
            refs.append('<Relationship Id="s" Type="urn:rel/sharedStrings" '
                        'Target="/xl/sharedStrings.xml"/>')
            z.writestr("xl/sharedStrings.xml", '<sst xmlns="urn:sheet">' + strings + '</sst>')
        z.writestr("xl/workbook.xml", '<workbook xmlns:r="urn:rel"><sheets>' +
                   "".join(sheets) + '</sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", "<Relationships>" + "".join(refs) +
                   "</Relationships>")
    return buf.getvalue()


class Quality(unittest.TestCase):
    def test_short_text_only_and_original_cli(self):
        with TemporaryDirectory() as d:
            stage=Path(d).resolve()
            data={"a.txt":b"Exact.\n", "b.json":b'{"v":0}', "long.md":b"x"*513,
                  "raw.bin":b"raw", "local.csv":b"\xff"}
            for name,body in data.items():
                (stage/name).write_bytes(body)
            output=stage/"out.zip"
            sizes=package(stage,output,data)
            self.assertEqual(sizes,{k:len(v) for k,v in data.items()})
            self.assertEqual(package(stage,output,data,receipt=True),{
                "sizes":sizes,"readback":{"a.txt":"Exact.\n","b.json":'{"v":0}'}})

    def test_capped_text_and_unchanged_good_zip(self):
        with TemporaryDirectory() as d:
            stage=Path(d).resolve()
            files=[f"{i}.txt" for i in range(8)]
            for name in files:
                (stage/name).write_bytes(b"x"*512)
            output=stage/"out.zip"
            report=package(stage,output,files,receipt=True)
            self.assertEqual(len(report["readback"]),3)
            before=output.read_bytes()
            (stage/"bad.json").write_text('{"x":2,"x":1}')
            with self.assertRaisesRegex(ValueError,"duplicate"):
                package(stage,output,files+["bad.json"],receipt=True)
            self.assertEqual(before,output.read_bytes())

    def test_duplicate_keys_at_any_level(self):
        for value in (b'{"unit":2,"unit":2}', br'[{"x":1,"\u0078":3}]'):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "duplicate"):
                validate("a.json", value)

    def test_invalid_numbers(self):
        for token in ("1e999", "-1e999", "NaN", "Infinity", "-Infinity", "01", "1.", ".1"):
            with self.subTest(token=token), self.assertRaises(ValueError):
                validate("a.json", ('{"value":[' + token + ']}').encode())

    def test_valid_numbers_and_distinct_keys(self):
        validate("a.json", b'[{"n":0,"N":1e307},{"n":-0.25,"name":"NaN"}]')

    def test_rejects_unused_and_placeholder_strings(self):
        for rich in ("<t>  </t>", "<t>TODO</t>", "<r><t>place</t></r><r><t>holder</t></r>"):
            with self.subTest(rich=rich), self.assertRaisesRegex(ValueError, "no populated"):
                validate("a.xlsx", book('<c t="s"><v>0</v></c>', "", strings=
                                        f"<si>{rich}</si><si><t>Unused title</t></si>"))

    def test_inline_placeholder(self):
        with self.assertRaisesRegex(ValueError, "no populated"):
            validate("a.xlsx", book('<c t="inlineStr"><is><t>TBD</t></is></c>'))

    def test_rejects_broken_index(self):
        for index in ("-1", "1", "text"):
            with self.subTest(index=index), self.assertRaisesRegex(ValueError, "bad shared"):
                validate("a.xlsx", book(f'<c t="s"><v>{index}</v></c>',
                                        strings="<si><t>Actual amount</t></si>"))

    def test_valid_zero_formula_or_real_text_alongside_empty_sheet(self):
        for row in ('<c><v>0</v></c>', '<c><f>SUM(A1:A2)</f><v/></c>',
                    '<c t="s"><v>1</v></c>', '<c t="inlineStr"><is><t>Text</t></is></c>'):
            with self.subTest(row=row):
                validate("a.xlsx", book("", '<c t="s"><v>0</v></c>' + row, "",
                                        strings="<si><t>TODO</t></si><si><t>Units</t></si>"))


if __name__ == "__main__":
    unittest.main()
