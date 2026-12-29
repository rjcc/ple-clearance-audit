"""Small evidence previews. Executed only in the task, with explicit input/output roots."""
from pathlib import Path
from zipfile import ZipFile
import csv, json, os, re, sys, time

ALLOWED = {".md", ".txt", ".json", ".pdf", ".docx", ".xlsx", ".csv", ".dxf"}
IGNORE = {"output", "outputs", "artifacts", "verifier", "tests", "node_modules", "__pycache__"}

def clipped(value, limit=300):
    value = " ".join(str(value).split())
    return value if len(value) <= limit else value[:limit-1] + "…"

def files(root, destination):
    if (not root.is_absolute() or root.parent == root or not root.is_dir()
            or root.resolve() != root or root not in destination.parents):
        return []
    found = []
    for i, (base, dirs, items) in enumerate(os.walk(root, followlinks=False)):
        if i >= 180 or len(found) >= 250:
            break
        dirs[:] = sorted(x for x in dirs if x.casefold() not in IGNORE
                         and not x.startswith(".") and not (Path(base)/x).is_symlink()
                         and Path(base)/x != destination.parent)[:80]
        for name in sorted(items)[:200]:
            p = Path(base)/name
            if (name.startswith((".", "~")) or name.casefold() in ("task.md", "instruction.md")
                    or p == destination or p.suffix.lower() not in ALLOWED
                    or p.is_symlink() or not p.is_file() or len(str(p.relative_to(root))) > 225):
                continue
            if 0 < p.stat().st_size <= 45_000_000:
                found.append(p)
    order = {ext:i for i,ext in enumerate((".csv",".md",".xlsx",".docx",".json",".txt",".pdf",".dxf"))}
    return sorted(found, key=lambda p: (order[p.suffix.lower()],
                        "template" not in p.stem.casefold(), p.stat().st_size, str(p)))[:120]

def sheet_preview(path):
    from openpyxl import load_workbook
    with ZipFile(path) as z:
        if sum(x.file_size for x in z.infolist()) > 25_000_000:
            raise ValueError("large workbook")
    b = load_workbook(path, read_only=True, data_only=False, keep_links=False)
    try:
        for s in b.worksheets[:6]:
            guidance = bool(re.search("instruction|read.?me|guidance|notes", s.title, re.I))
            for i, row in enumerate(s.iter_rows(max_row=7 if guidance else 3,
                                                max_col=40, values_only=True),1):
                vals = [str(x).strip() if x is not None else "" for x in row]
                while vals and not vals[-1]:
                    vals.pop()
                if vals:
                    yield f"{s.title}!{i}", " | ".join(vals), (8 if guidance else 7 if i==1 else 2)
    finally:
        b.close()

def csv_preview(path):
    if path.stat().st_size > 8_000_000:
        return
    with path.open("r",encoding="utf-8-sig",newline="") as f:
        it=csv.reader(f,strict=True)
        header=next((r for r in it if r and not r[0].lstrip().startswith("#")),None)
        if not header or len(header)>100:
            return
        keys={}
        n=0
        for i,row in enumerate(it):
            if not row:
                continue
            if len(row)!=len(header) or n>=40000:
                return
            n+=1
            if n==1:
                yield "sample", " | ".join(row), 6
            if len(header)>2 and len(keys)<801 and all(row[:2]):
                keys[tuple(row[:2])]=keys.get(tuple(row[:2]),0)+1
        if not n:
            return
        summary=f"{n} rows. Header: "+" | ".join(header)
        if 1<len(keys)<=800 and sum(keys.values())==n and len(keys)<n:
            summary+=f". {len(keys)} distinct pairs in the first two columns. Preserve keys when grouping repeated observations."
        yield "table", summary, 12

def snippets(p, deadline):
    ext = p.suffix.lower()
    if ext==".xlsx":
        yield from sheet_preview(p)
    elif ext==".csv":
        yield from csv_preview(p)
    elif ext==".docx":
        from xml.etree import ElementTree as ET
        with ZipFile(p) as z:
            if z.getinfo("word/document.xml").file_size > 5_000_000:
                return
            body=ET.fromstring(z.read("word/document.xml"))
        for n,para in enumerate(body.iterfind(".//{*}p"),1):
            if n>350: break
            yield f"paragraph {n}", "".join(t.text or "" for t in para.iterfind(".//{*}t")), 3
    elif ext==".pdf":
        import fitz
        with fitz.open(str(p)) as doc:
            for i in range(min(len(doc),12)):
                if time.monotonic()>=deadline: break
                lines=[clipped(x,180) for x in doc[i].get_text().splitlines() if x.strip()]
                for j in range(0,min(len(lines),120),3):
                    yield f"page {i+1}", " ".join(lines[j:j+3]), 1
    elif ext==".dxf":
        with p.open(errors="replace") as f:
            pairs=zip(f,f)
            layers=set()
            for i,(code,val) in enumerate(pairs):
                if i>80000 or len(layers)>=24: break
                if code.strip()=="8": layers.add(clipped(val,36))
            if layers: yield "layers",", ".join(sorted(layers)),2
    else:
        with p.open(encoding="utf-8-sig",errors="replace") as f:
            for n,line in enumerate(f,1):
                if n>350: break
                yield f"line {n}", line[:1200], 6 if ext==".md" else 3

def preview(root, dest, keywords, budget=10000):
    deadline=time.monotonic()+20
    hits=[]
    unread=0
    paths=files(root,dest)
    for path in paths:
        if time.monotonic() >= deadline: break
        rel=path.relative_to(root).as_posix()
        options=[]
        try:
            for label,raw,base in snippets(path, deadline):
                item=clipped(raw,500 if base>=6 else 270)
                if len(item)<6: continue
                words=set(re.findall(r"[A-Za-z]{4,}",item.lower()))
                score=base+min(6,len(words & keywords))+int(bool(re.search("[0-9]",item)))
                if re.search(r"supersed|shall |mandatory|govern|schema|require|format|override|cancelled",item,re.I):
                    score+=2
                if re.search(r'["{}].*[:{]',item) and path.suffix.lower()==".md":
                    score+=6
                options.append((score,label,item))
        except Exception:
            unread+=1
            continue
        seen=set()
        for score,label,item in sorted(options,key=lambda v:-v[0]):
            if item in seen: continue
            seen.add(item)
            hits.append((len(seen)-1, -score, rel, label, item))
            if len(seen)>=6: break
    lines=[]
    for _,_,rel,label,item in sorted(hits):
        line=json.dumps([rel,label,item],ensure_ascii=False,separators=(",",":"))
        size=len(line.encode("utf-8"))+1
        if size <= budget:
            lines.append(line)
            budget -= size
        if budget<64: break
    return {"records":lines,"candidates":len(paths),"skipped":unread}

if __name__=="__main__":
    print(json.dumps(preview(Path(sys.argv[1]),Path(sys.argv[2]),set(sys.argv[3:])) ,
                     ensure_ascii=False,separators=(",",":")))
