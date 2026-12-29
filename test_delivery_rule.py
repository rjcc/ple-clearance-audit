import io,json,subprocess,sys,tempfile,unittest
from zipfile import ZipFile
from pathlib import Path
from openpyxl import Workbook,load_workbook
from grouped_preview import preview
from tabular_rule import derive

class TableTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.out=self.root/"out"/"bundle.zip"
        self.names=["results.json","note.md","sheet.xlsx"]
        self.data=self.root/"source.csv"
        self.data.write_text("tag,cycle,cost\n01,First,-9\n01,First,5\n02,First,4\n02,Next,2\n")
        (self.root/"rules.md").write_text("Clause 32. Grant CLEAR below 2. Use REFER otherwise.")
        book=Workbook()
        book.active.append(["cycle","cost","tag","class"])
        book.create_sheet("Readme").append(["Keep me"])
        book.save(self.root/"form.xlsx")
        self.params=dict(label_column="class",total_field="amount",count_field="count",if_true="CLEAR",
                         if_false="REFER",threshold=2,operator="<",citation="Clause 32")
        self.expected=preview(self.root,self.out,["cycle","tag"])
    def resolve(self):
        return derive(self.root,self.out,self.names,self.expected,self.params)
    def test_rows_and_comparisons(self):
        spec=self.resolve()
        self.assertEqual(spec["totals"],{"count":3,"amount":2})
        self.assertEqual(spec["rows"],[["First",-4,"01","CLEAR"],["First",4,"02","REFER"],["Next",2,"02","REFER"]])
        self.assertEqual(spec["comparisons"][2],"2 < 2 is false")
    def test_untrusted_or_ambiguous_rule(self):
        for k,v in dict(label_column="absent",threshold=200,citation="Clause 3a",if_false="VOID").items():
            before=self.params[k]
            self.params[k]=v
            with self.assertRaises(ValueError):
                self.resolve()
            self.params[k]=before
        (self.root/"more.txt").write_text("Clause 32. CLEAR at 2, REFER otherwise.")
        with self.assertRaises(ValueError):
            self.resolve()
    def test_protect_group_key_and_resolve_unique_label(self):
        (self.root/"rules.md").write_text("Clause 32. Class is CLEAR below 2, REFER otherwise.")
        self.params.update(label_column="tag",total_field="cost")
        spec=self.resolve()
        self.assertEqual(spec["rows"][0],["First",-4,"01","CLEAR"])
        self.assertEqual(spec["totals"],{"cost":2,"count":3})
    def test_no_guess_on_ambiguous_header(self):
        self.params.update(label_column="cycle",total_field="cost")
        with self.assertRaisesRegex(ValueError,"grouping key"):
            self.resolve()
        (self.root/"rules.md").write_text("Clause 32. Class is CLEAR below 2, REFER otherwise.")
        self.params.update(total_field="sum")
        with self.assertRaisesRegex(ValueError,"grouping key"):
            self.resolve()
    def test_file_citation_requires_an_explicit_unique_location(self):
        self.params["citation"]="rules.md"
        self.assertEqual(self.resolve()["citation"],"rules.md / Clause 32")
        for rule in ["CLEAR below 2, REFER otherwise.",
                     "Section 2. CLEAR below 7, REFER otherwise.",
                     "Section 5 and clause 6. CLEAR below 2, REFER otherwise.",
                     "Section 7. CLEAR below 2, REFER otherwise.\\nSection 8. CLEAR below 2, REFER otherwise."]:
            (self.root/"rules.md").write_text(rule.replace("\\n","\n"))
            with self.assertRaises(ValueError):
                self.resolve()
    def test_reference_is_not_a_prefix_or_a_threshold(self):
        for ref,limit in [("Clause 3",2),("Clause 32",32)]:
            self.params.update(citation=ref,threshold=limit)
            with self.assertRaises(ValueError):
                self.resolve()
    def test_changed_source(self):
        self.data.write_text(self.data.read_text().replace("-9","8"))
        with self.assertRaises(ValueError):
            self.resolve()
    @unittest.skipIf(sys.platform=="win32","Linux supports the complete relay argument size")
    def test_full_relay(self):
        def contents(file):
            return Path(__file__).with_name(file+".py").read_text(encoding="utf8").split('if __name__')[0]
        code="\n".join([contents("package_guard"),contents("tabular_render"),
            '_csv_module = {"__name__":"csv_input"}',
            "exec("+json.dumps(contents("grouped_preview"))+", _csv_module)",
            'summarize = _csv_module["preview"]',Path(__file__).with_name("tabular_rule.py").read_text(encoding="utf8")])
        arg=json.dumps([str(self.root),str(self.out),self.names,self.expected,self.params])
        result=subprocess.run([sys.executable,"-I","-c",code,arg],capture_output=True,text=True,timeout=20)
        self.assertEqual(result.returncode,0,(result.stdout+result.stderr)[-400:])
        with ZipFile(self.out) as z:
            self.assertEqual(z.namelist(),self.names)
            self.assertIn("Clause 32",z.read("note.md").decode())
            self.assertEqual(json.loads(z.read("results.json")),{"amount":2,"count":3})
            book=load_workbook(io.BytesIO(z.read("sheet.xlsx")))
            self.assertEqual(list(book.active.values)[-1],("Next",2,"02","REFER"))
            self.assertEqual(book["Readme"]["A1"].value,"Keep me")
