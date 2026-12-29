"""Inspect only a newly created archive. Preserve manually modified archives."""
import hashlib
if "package" not in globals():
    from package_guard import package, validate, leaf, Path, ZipFile, BadZipFile, io, tempfile, os, json

def ident_bytes(data):
    return hashlib.sha256(data).hexdigest()

def archive_state(path,names):
    if (not path.is_file() or path.is_symlink() or path.stat().st_size>64*1024**2
            or any(p.is_symlink() for p in path.parents)):
        return None
    original=path.read_bytes()
    comments={}
    members={}
    with ZipFile(io.BytesIO(original)) as package_file:
        if sorted(package_file.namelist())!=sorted(names) or sum(f.file_size for f in package_file.infolist())>128*1024**2:
            return None
        for name in names:
            leaf(name)
            data = package_file.read(name)
            members[name] = ident_bytes(data)
            warnings = []
            validate(name,data,warnings)
            if warnings:
                comments[name]=warnings[:6]
    return dict(archive=ident_bytes(original),members=members,review=comments)

def refresh(path,names,baseline):
    """Refresh only when a known complete draft and its staging files diverge."""
    current=archive_state(path,names)
    if not current or current["archive"]!=baseline:
        return "changed"
    changed=False
    expected={}
    new={}
    for name in names:
        p=path.parent/name
        if not p.is_file() or p.is_symlink() or p.stat().st_size>64*1024**2:
            return "incomplete"
        data=p.read_bytes()
        warnings=[]
        validate(name,data,warnings)
        if warnings:
            new[name]=warnings
        expected[name]=ident_bytes(data)
        if expected[name]!=current["members"][name]:
            changed=True
    if not changed:
        return "unchanged"
    if any(name not in current["review"] or len(msg)>len(current["review"][name])
           for name,msg in new.items()):
        return "regressed"
    if sum(map(len,new.values()))>=sum(map(len,current["review"].values())):
        return "no improvement"
    # Validate and rebuild elsewhere before replacing the exact known draft.
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        pending=Path(temp)/"next.zip"
        package(path.parent,pending,names,exclusive=True)
        checked=archive_state(pending,names)
        if (not checked or checked["members"]!=expected or checked["review"]!=new
                or not path.is_file() or path.is_symlink() or ident_bytes(path.read_bytes())!=baseline):
            return "changed"
        os.replace(pending,path)
    return "refreshed"

def missing_inventory(path,names):
    """Report only explicitly requested files under a fresh, still empty ZIP target."""
    if path.exists() or path.is_symlink() or any(p.is_symlink() for p in path.parents):
        return {}
    review={}
    for name in names:
        leaf(name)
        p=path.parent/name
        if p.is_symlink() or (p.exists() and not p.is_file()):
            return {}
        if not p.exists() or p.stat().st_size==0:
            review[name]="missing or empty"
        elif p.stat().st_size<=32*1024**2:
            try:
                validate(name,p.read_bytes())
            except (ValueError,RuntimeError,KeyError,OSError,BadZipFile):
                review[name]="invalid file format"
    return dict(incomplete=True,review=review or {path.name:"missing final ZIP"})

if __name__=="__main__":
    import sys
    mode,path,*names=sys.argv[1:]
    path=Path(path)
    if mode=="review":
        state=archive_state(path,names)
        if state:
            # Only consider staged sources that exactly match our first archive.
            state["owned"]=all((path.parent/n).is_file() and not (path.parent/n).is_symlink()
                and (path.parent/n).stat().st_size<=64*1024**2 and ident_bytes((path.parent/n).read_bytes())==v
                for n,v in state["members"].items())
        print(json.dumps(state or missing_inventory(path,names)))
    else:
        print(json.dumps(dict(status=refresh(path,names,mode))))
