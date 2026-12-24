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
git -C entry -c user.name="Local check" -c user.email="local-check@example.invalid" commit -qm "Temporary local model test only"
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
result=0
uv run python -m kit check ../entry --work "$base/out" --model-base-url http://localhost:8901/v1 --cancel-test || result=$?
python3 - <<'PY'
import json
from pathlib import Path
report=json.loads(Path("../out/check.json").read_text())
print("Kit stages:", [(s["name"],s["status"]) for s in report["stages"]])
print("Local check only. ready =",report["ready"], "reason =",report.get("unready"))
assert not report["ready"]
# Only print tool identifiers, never actual arguments, output or headers.
import re
mp=Path("../out/mcp.json")
if mp.exists():
    out=json.loads(mp.read_text())
    print("Relay request counts:",out.get("kinds"))
    log=str(out.get("log",[]))
    print("Top-level steps:",len(out.get("steps",[])))
    print("Named actions:",re.findall(r"pi: ([a-zA-Z0-9_]+) [{]",log)[:30])
    print("Model usage:",out.get("usage"))
for s in report["stages"]:
    if s["name"] in ("mcp","cancel","smoke") and s["status"]!="pass":
        print("::warning::Review "+s["name"]+" stage ("+s["status"]+")")
PY
exit "$result"
