#!/usr/bin/env bash
set -euo pipefail
# Requires bash, git, Docker, and checkouts at the revisions in README.md.
here=$(cd "$(dirname "$0")" && pwd)
scratch=$(mktemp -d)
mkdir "$scratch/code"
for task in data-hall-mep-routing data-hall-mep-routing-offset; do
  mapfile -t matches < <(find "$1/artifacts/$task/files" -type f -name solution.py)
  test "${#matches[@]}" = 1
  file=${matches[0]}
  case "$task" in
    data-hall-mep-routing) hall=A; blob=413987bee78e1ce97d9f3d620f5f4d403d57396d ;;
    *) hall=B; blob=1cc103450907d74a7924c2cc8fddbbeefc1005da ;;
  esac
  test "$(git hash-object "$file")" = "$blob"
  cp "$file" "$scratch/code/$hall.py"
done
cp "$here/mesh.py" "$2/verify.py" "$scratch/code/"
chmod 755 "$scratch/code"
chmod 644 "$scratch/code/"*.py
docker build -q -t ple-geometry:local - <<'EOF'
FROM python:3.12-bookworm
RUN pip install --no-cache-dir --only-binary=:all: ifcopenshell==0.8.4 numpy==2.2.6
EOF
docker run --rm --network none --read-only --cap-drop=ALL --security-opt=no-new-privileges \
  --memory=2g --cpus=2 --pids-limit=128 --user 65534:65534 --tmpfs /tmp:rw,size=128m,mode=1777 \
  -e OPENBLAS_NUM_THREADS=1 -e HOME=/tmp -v "$scratch/code:/study:ro" ple-geometry:local \
  sh -ec 'mkdir /tmp/a /tmp/b
    python -IB /study/A.py /tmp/a/Hall-A.ifc
    python -IB /study/B.py /tmp/b/Hall-B.ifc
    python -B /study/mesh.py /tmp/a/Hall-A.ifc /tmp/b/Hall-B.ifc'
