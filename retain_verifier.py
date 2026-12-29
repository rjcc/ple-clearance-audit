"""Collect only verifier outputs after the official evaluator has returned."""
import json
import shutil
from pathlib import Path

def collect(results,private):
    if results.is_symlink() or not results.is_dir():
        return 0
    root=results.resolve()
    options=[]
    summary=root/"results.json"
    if summary.is_file() and not summary.is_symlink() and summary.stat().st_size<2000000:
        try:
            for row in json.loads(summary.read_bytes()).get("tasks",[]):
                for field in ("graded_by","trial"):
                    text=row.get(field,"")
                    if isinstance(text,str) and text and not Path(text).is_absolute() and ".." not in Path(text).parts:
                        options.append(root/text/"verifier")
        except (ValueError,UnicodeError,AttributeError):
            pass
    options.extend(sorted(root.glob("attempt*/jobs/dev/*/verifier")))
    files=("grade.json","grade.log","test-stdout.txt","GRADER_FAILED.txt","reward.txt","reward.json")
    copied=total=0
    for idx,d in enumerate(dict.fromkeys(options)):
        if idx>=8: break
        if not d.is_dir() or d.resolve()!=d or not d.is_relative_to(root):
            continue
        for basename in files:
            path=d/basename
            if path.is_symlink() or not path.is_file() or path.resolve()!=path:
                continue
            if path.stat().st_size>6000000 or total+path.stat().st_size>24000000:
                continue
            total+=path.stat().st_size
            target=private/f"trial{idx}"/basename
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(path,target)
            copied+=1
    return copied

if __name__=="__main__":
    print("Private verifier files retained:",collect(Path("results"),Path("private-verifier")))
