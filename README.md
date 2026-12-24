# The Missing 120 mm

This branch reproduces the audit for the [Kaggle writeup](https://www.kaggle.com/competitions/physical-engineerings-last-exam/writeups/the-missing-120-mm). It is separate from the [submitted commit](https://github.com/rjcc/ple-clearance-audit/commit/1d04b5c5b6c3aaee46f81683939be5dfc9a80082). The latter preserves the [official Pi starter](https://github.com/physical-engineerings-last-exam/submission-template/tree/22c26a93a9e4974b16e4351faab0e860ff9fb24f) and its recorded artifacts unchanged. Credit to Google and the PLE authors. No fresh model scores are claimed.

## Reproduce

From a clone on this audit branch, run the following with Python 3.12 and Node 24. The analysis reads public outputs, without running generated engineering scripts in audit.py. The alternative harnesses deliberately omit the original artifacts.

```sh
git worktree add --detach ../entry 1d04b5c5b6c3aaee46f81683939be5dfc9a80082
git worktree add --detach ../checks 33679743b4abc54d675090922286c0f08a7e582c
git worktree add --detach ../timing ee60b8687c148e56d3af97ee87cc2cb663543ee3
python audit.py ../entry
(cd ../checks && python -B -m unittest -v test_verify)
node ../timing/test-earlysave.mjs ../entry/artifacts
```

## What the checks measure

- [Verification](https://github.com/rjcc/ple-clearance-audit/tree/verification) measures detection of 16 synthetic errors with positive and negative controls.
- [Early save](https://github.com/rjcc/ple-clearance-audit/tree/early-save) replays counts of past tool results and tests when a reminder could fire. It cannot predict what the agent would do next.
- The width calculation uses two closed panels across the same section. Review the lines defining the aisle and door geometry in each saved solution. A nominal grid dimension, an open sliding door and a required clear walking space are different constraints. No causal grading attribution is assumed.
- The estimate sensitivity uses Table 1 and Table 3 in the engineer's estimate memo. The comparator is the [PLE paper](https://arxiv.org/abs/2610.30537), section 3.1. Numeric agreement alone cannot establish the scope of a pay item.
- Cost points are published [PLE development averages](https://ple-bench.com/leaderboard?set=dev) with Pi held fixed, read 24 December 2026. They are separate from the one recorded starter run.

See the [official competition kit](https://github.com/google-research/ple/tree/40357c967e22240509792623c54ffd4a61e044d3) for environment setup. Validate the submitted tree and run a live smoke test using your own local proxy. Keep credentials outside this repository. Do not promote a modified harness until all 29 development outputs have been regenerated and verified.

## Exported geometry experiment

From this branch with the two worktrees above, run `bash mesh.sh ../entry ../checks` on Linux with Docker installed. This separate step checks the two published generator file identities, executes them inside an unprivileged offline container with temporary output, and reopens both IFC4 files using IfcOpenShell 0.8.4. The generated models are discarded when the container exits.

The reader groups doors with the same world Y and Z extents and inspects the inner two of each row of four. It requires all eight box corners and confirms mesh volume against the bounding box before using the experimental branch's gap function. It tests contact, the measured boundary, a one-millimetre change and the nominal design requirement. The translation controls use copies of the measured coordinates. They leave all files unchanged.

This tests a static geometrical interpretation. No inference is made about door motion, the hidden grading checks or a change in model reward.

The reader separately brackets each hall’s nominal cross-aisle centerline between the nearest equipment extents in every row and between containment roof edges in every roof strip. It includes racks and in-row cooling units and omits perimeter cooling units. Each measurement uses that class of geometry alone, at its own elevation and transverse location.

## How much can one extra attempt buy?

Run `python retries.py ../entry` with Python 3.12. This reads the public [Hugging Face team’s results](https://github.com/NielsRogge/harbor-hf-jobs/blob/20ac2ffd2d1b90e51ede54630d1c822440e68c1b/docs/HANDOFF.md#L638-L1148) at a fixed revision. See their [protocol and limitations](https://github.com/NielsRogge/harbor-hf-jobs/blob/20ac2ffd2d1b90e51ede54630d1c822440e68c1b/docs/ple-results.md). An optional second argument supplies the same Markdown file from disk. Its Git file ID is checked. No private traces, task content, credentials or judge calls are needed.

The primary cohort includes the six complete per-task tables explicitly marked terminus-2, 150 turns, dataset 9ca4de8. Each of 29 task IDs must match the submitted manifest. These are third-party results. The harness has no image input. The supplied Pi run is from a different setup. Do not combine their scores. The secondary Kimi/Codex table tests whether a ranking transfers to one different setup. The provider changes too.

For each model, exclude all of its family (Kimi, Hy4, GLM or Inkling). Rank the same tasks using either the smallest mean or the largest average within-model reward range on the remaining models. Break ties alphabetically. Do this before examining the held-out rewards. A uniform subset gives each task inclusion probability k/29. Generalization here is to other models on known tasks. This does not supply a routing rule for unseen tasks.

For a particular task with three reported rewards a ≤ b ≤ c, a uniformly chosen pair has maxima b, c and c. If a perfect reviewer always keeps the better output, the mean gain over one random attempt is (c − a)/3. At constant pairwise accuracy p the gain scales by 2p − 1. The program verifies the identity by enumeration. It averages task gains over all tasks and then weights the six models equally. Figures use the published rounded values. Task counts measure attempts, not dollars or wall time. No real selector was fitted or scored.

## Server startup

After the official build, the workflow launches the installed `serve.py` inside its Docker image without external networking. A loopback client opens three WebSocket connections and checks the documented no-task error. This probes startup and protocol handling only. Live model execution, file relay and successful task completion still require the official check with a configured proxy.
