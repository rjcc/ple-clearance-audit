"""Build a typed report from an explicit field mapping and a cited classification rule."""
import json
import operator
import re
from pathlib import Path
from decimal import Decimal
from zipfile import ZipFile

if "render" not in globals():
    from tabular_render import render
    from grouped_preview import preview as summarize


def check_spec(truth, reason):
    if not truth:
        raise ValueError(reason)


def number_cell(raw):
    value=Decimal(str(raw))
    check_spec(value.is_finite() and abs(value)<10**15, "Value outside the supported numeric range.")
    n=int(value) if value==int(value) else float(value)
    check_spec(Decimal(str(n))==value,"The value does not round-trip as a spreadsheet number.")
    return n


def derive(root,dest,names,expected,params):
    from openpyxl import load_workbook
    root=Path(root)
    dest=Path(dest)
    check_spec(root.is_absolute() and root!=root.parent and root.resolve()==root and
               root in dest.parents and dest.resolve()==dest, "Use a direct task path.")
    check_spec(len(names)==3 and {Path(n).suffix.lower() for n in names}=={".xlsx",".md",".json"},
               "Use individual tools for this inventory.")
    fields={Path(n).suffix.lower():n for n in names}
    keys=expected["keys"]
    grouped=summarize(root,dest,keys)
    check_spec(grouped==expected and len(grouped["totals"])==1,"Ambiguous or modified CSV.")
    metric=next(iter(grouped["totals"]))
    label=params["label_column"]
    total=params["total_field"]
    count=params["count_field"]
    yes=params["if_true"]
    no=params["if_false"]
    boundary=number_cell(params["threshold"])
    op=params["operator"]
    citation=params["citation"]
    for token in [yes,no,total,count,label,citation]:
        check_spec(isinstance(token,str) and re.fullmatch(r"[\w§][\w .:#/-]{0,70}",token),"Use short literal field names, labels and citation.")
    check_spec(yes!=no and count!=total,"Use distinct names.")
    tests={">=":operator.ge,">":operator.gt,"<":operator.lt,"<=":operator.le,"==":operator.eq,"!=":operator.ne}
    check_spec(op in tests,"Unsupported threshold operator.")
    books=[]
    references=[]
    for i,path in enumerate(root.iterdir()):
        check_spec(i<200,"Too many inputs. Use individual tools.")
        if path.is_symlink() or path.name.startswith(".") or not path.is_file() or path.stat().st_nlink!=1:
            continue
        if path.suffix.lower()==".xlsx":
            books.append(path)
        if path.suffix.lower() in {".md",".txt"} and path.stat().st_size<=100000:
            text=path.read_text(encoding="utf-8-sig")
            for line in text.splitlines():
                if len(line)>1000:
                    continue
                markers=list(re.finditer(r"(?i)(?:\b(?:section|clause|article|rule|sec[.])|§)\s*\d+(?:[.]\d+)*[a-z]?\b",line))
                if citation.casefold()==path.name.casefold():
                    # A file by itself is not a clause. Recover only a single explicit
                    # locator on the same line as the two labels and numeric boundary.
                    if len(markers)!=1:
                        continue
                    location=markers[0].group()
                elif re.search(r"(?<!\w)"+re.escape(citation)+r"(?![\w]|[.]\d)",line,re.I):
                    location=citation
                else:
                    continue
                rule_text=line
                for marker in reversed(markers):
                    rule_text=rule_text[:marker.start()]+" "+rule_text[marker.end():]
                if (all(re.search(r"(?<!\w)"+re.escape(term)+r"(?!\w)",rule_text) for term in (yes,no)) and
                    any(Decimal(s)==Decimal(str(boundary)) for s in re.findall(r"(?<!\w)[+-]?\d+(?:\.\d+)?",rule_text))):
                    references.append((path.name,line,location))
    check_spec(len(references)==1,"Use a source citation, two exact labels and the numeric threshold from one unique rule line.")
    check_spec(len(books)==1 and books[0].stat().st_size<6_000_000,"Expected one small workbook template.")
    with ZipFile(books[0]) as z:
        check_spec(sum(f.file_size for f in z.infolist())<25_000_000,"Workbook too large.")
    wb=load_workbook(books[0],read_only=True,keep_links=False)
    try:
        h=list(next(wb.active.iter_rows(min_row=1,max_row=1,max_col=64,values_only=True)))
        while h and h[-1] is None:
            h.pop()
    finally:
        wb.close()
    # A grouping key is never a writable classification. Recover only when the
    # total field names a unique numeric slot and the source names the other.
    if label in keys:
        extras=[x for x in h if x not in keys]
        candidates=[x for x in extras if x!=total]
        check_spec(len(extras)==2 and extras.count(total)==1 and len(candidates)==1 and
                   isinstance(candidates[0],str) and candidates[0].strip() and
                   re.search(r"(?<!\w)"+re.escape(candidates[0])+r"(?!\w)",references[0][1],re.I),
                   "A grouping key cannot be the label. Choose a non-key classification header.")
        label=candidates[0]
    rest=[x for x in h if x not in keys and x!=label]
    check_spec(len(h)==len(keys)+2 and len(set(h))==len(h) and len(rest)==1 and
               all(isinstance(x,str) and x.strip() for x in h) and label in h and label not in keys,
               "Choose the template heading for the text labels. The other non-key column gets the numeric sum.")
    rows=[]
    comparisons=[]
    for g in grouped["groups"]:
        val=number_cell(g["sums"][metric])
        match=tests[op](Decimal(str(val)),Decimal(str(boundary)))
        record=dict(zip(keys,g["id"]))
        record[label]=yes if match else no
        record[rest[0]]=val
        rows.append([record[k] for k in h])
        comparisons.append(f"{val} {op} {boundary} is {str(match).lower()}")
    return dict(template=books[0].name,headers=h,rows=rows,sheet_file=fields[".xlsx"],
                json_file=fields[".json"],matrix_file=fields[".md"],
                totals={count:len(rows),total:number_cell(grouped["totals"][metric])},
                comparisons=comparisons,citation=references[0][0]+" / "+references[0][2])


if __name__=="__main__":
    import sys
    try:
        root,dest,names,expected,params=json.loads(sys.argv[1])
        spec=derive(root,dest,names,expected,params)
        render(Path(root),Path(dest),names,spec)
        print(json.dumps(dict(saved=True,rows=len(spec["rows"]),totals=spec["totals"],
                              citation=spec["citation"],headers=spec["headers"],sample=spec["rows"][:2])))
    except Exception as exc:
        print("No confirmed report. "+type(exc).__name__+" "+str(exc)[:230])
        sys.exit(1)
