# SPDX-License-Identifier: Apache-2.0
"""Single-sentence prompt ablation on an isolated copy of the Guard revision."""
from pathlib import Path

p = Path("entry/harness.py")
original = p.read_text()
where = '  prompt = NOTE.format(workdir=session.workdir)'
sentence = (" For arithmetic, use Python through bash to compute with explicit units,"
            " write the calculated value directly where possible and read back the result.")
assert original.count(where) == 1
modified = original.replace(where, where + " + " + repr(sentence))
compile(modified, "harness.py", "exec")
p.write_text(modified)
print("Synthetic numerical treatment in disposable copy:", sentence, flush=True)
