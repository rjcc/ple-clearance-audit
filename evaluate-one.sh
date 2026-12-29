#!/usr/bin/env bash
# Check the pinned model/kit in a disposable copy. Never push this copy.
set -euo pipefail
base=$PWD
case "$MODEL" in
  Qwen3-1.7B) expected=061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a ;;
  Qwen3-4B) expected=8c2f07f26af9747e41988551106f149b03eb9b5cb6df636027b6bf6278473300 ;;
  *) exit 2 ;;
esac
mkdir -p entry bin
git -C source archive "$REV" -- . ':(exclude)artifacts' | tar -xf - -C entry
python3 - <<'PY'
from pathlib import Path
import os
p=Path("entry/submission.yaml")
s=p.read_text()
assert s.count("model_api: google-cloud/claude-opus-5-5")==1
p.write_text(s.replace("model_api: google-cloud/claude-opus-5-5",
                       f"model_api: openai-compatible/{os.environ['MODEL']}\nmodel_base_url: https://llm.example.org/v1"))
assert not Path("entry/artifacts").exists()
PY
git -C entry init -q
git -C entry add -A
git -C entry -c user.name="Local check" -c user.email="local-check@example.invalid" commit -qm "Local development evaluation with Qwen3-4B"
echo "Testing source $REV with a local $MODEL override"
curl -fsSL --retry 3 --max-time 150 -o server.tgz https://github.com/ggml-org/llama.cpp/releases/download/b13705/llama-b13705-bin-ubuntu-x64.tar.gz
echo '64bcfdbe8ceec635bfec489b96963fa1e06d05a88ef6eb2a94a60ce2348a051b  server.tgz' | sha256sum --check -
tar xzf server.tgz -C bin
server=$(find "$base/bin" -name llama-server -type f -print -quit)
test -x "$server"
curl -fsSL --retry 3 --max-time 360 -o model.gguf "https://huggingface.co/Qwen/$MODEL-GGUF/resolve/main/${MODEL}-Q8_0.gguf"
echo "$expected  model.gguf" | sha256sum --check -
bridge=$(docker network inspect bridge --format '{{(index .IPAM.Config 0).Gateway}}')
test -n "$bridge"
MODEL_API_KEY=$(openssl rand -hex 24)
echo "::add-mask::$MODEL_API_KEY"
export MODEL_API_KEY
LD_LIBRARY_PATH="$(dirname "$server")" "$server" --model "$base/model.gguf" --alias "$MODEL" \
   -ngl 0 -t 4 -c 32768 -np 1 --jinja --reasoning off --chat-template-kwargs '{"enable_thinking":false}' \
   --host "$bridge" --port 8901 --api-key "$MODEL_API_KEY" --temp 0 --seed 42 > server.log 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for i in $(seq 1 100); do
   if ! kill -0 "$pid" 2>/dev/null; then tail -20 server.log; exit 1; fi
   if curl --noproxy '*' -fs "http://$bridge:8901/health" >/dev/null; then break; fi
   sleep 1
done
curl --noproxy '*' -fsS "http://$bridge:8901/health"
echo
cd ple
echo "Starting one official foundation-strategy evaluation. No hosted model or proxy."
# Keep all potential task content on the ephemeral runner.
# Give Harbor its own judge endpoint on the runner's private Docker bridge.
set +e
timeout --signal=INT --kill-after=200s 305m uv run python eval/run.py ../entry \
  --tasks foundation-strategy --trials 1 --attempts 1 --out ../results \
  --tasks-dir "$(cat ../task-root)" --model-base-url http://localhost:8901/v1 \
  > ../private-run.log 2>&1
rc=$?
set -e
echo "Evaluation process status $rc"
if ! test -f ../entry/artifacts/manifest.json; then
  echo 'No measured export. Full details are in the private review bundle.'
  exit 1
fi
set +e
uv run python -m kit artifacts ../entry --json > ../review.json 2>> ../private-run.log
kitrc=$?
set -e
python3 - <<'PY'
from pathlib import Path
import json
result=json.loads(Path("../results/results.json").read_bytes())["tasks"]
assert len(result)==1 and result[0]["id"]=="foundation-strategy"
r=result[0]
print("Trial measured:", r.get("measured") is True)
if r.get("measured") is True:
    print("Local score:",float(r['score']))
meta=json.loads(Path("../entry/artifacts/manifest.json").read_bytes())["tasks"]["foundation-strategy"]
print("Number of captured deliverables:",len(meta.get("files",{})))
assert r.get("measured") is True
# Summarize structural failure modes without publishing task data, model text or paths.
try:
    trace=json.loads(Path("../entry/artifacts/foundation-strategy/trajectory.json").read_bytes())
    steps=trace.get("steps") or []
    calls=[t for step in steps for t in (step.get("tool_calls") or [])]
    outcomes=[str(t.get("content", "")) for step in steps for t in ((step.get("observation") or {}).get("results") or [])]
    print("Steps:",len(steps))
    print("Source previews:",sum("distinct pairs in the first two columns" in x for x in outcomes))
    print("Write checks triggered:",sum("Check the source." in x for x in outcomes))
    print("Repaired staged archive:",any('"status": "refreshed"' in x for x in outcomes))
    for kind in ["read_file", "write_file", "exec"]:
        print(kind, sum(c.get("function_name")==kind for c in calls))
    print("Invalid binary file seen:",any("File is not a zip file" in x for x in outcomes))
    print("Unavailable workbook library:",any("No module named 'openpyxl'" in x for x in outcomes))
    print("Empty archive warnings:",sum("zip file empty" in x for x in outcomes))
    print("Verified workbook writes:",sum('"verified":' in x and '"sheet":' in x and '"bytes":' in x for x in outcomes))
except Exception:
    print("Aggregate trajectory diagnostics unavailable")
PY
python3 - <<'PY'
from pathlib import Path
from zipfile import ZipFile
import sys
sys.path.insert(0,str(Path("../source").resolve()))
from package_guard import validate
matches=list(Path("../entry/artifacts/foundation-strategy/files").rglob("submission.zip"))
if len(matches)==1:
    try:
        n=0
        with ZipFile(matches[0]) as z:
            if sum(x.file_size for x in z.infolist())>128*1024**2:raise ValueError
            for path in z.namelist():
                warnings=[]
                validate(path,z.read(path),warnings)
                n+=len(warnings)
        print("Preflight advisories:",n)
    except Exception:
        print("Archive needs private review.")
PY
test "$kitrc" = 0
uv run --with-requirements ../entry/requirements.txt python ../source/review_export.py ../entry ../review.json >> ../private-run.log 2>&1
echo "Required six-member ZIP passed the independent structural check."
test "$rc" = 0
