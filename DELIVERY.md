# Did the agent deliver the files?

The [submitted Pi commit](https://github.com/rjcc/ple-clearance-audit/tree/1d04b5c5b6c3aaee46f81683939be5dfc9a80082) and the [official starter](https://github.com/physical-engineerings-last-exam/submission-template/tree/22c26a93a9e4974b16e4351faab0e860ff9fb24f) have identical Git trees. The [inventory job](https://github.com/rjcc/ple-clearance-audit/actions/runs/52430612754/job/162188842149) checked all 112 files as a tree, verified the manifest entries for 39 captured deliverables and 29 final messages, and read all 29 trajectory headers. All name Claude Opus 5.5. The 26 traces with individual model labels account for 2,092 of 2,412 agent steps. The three ATIF v1.7 traces use a session label. None of these checks makes a new call to Opus.

## What happened on foundation

Twelve tasks expected a ZIP. All eleven exported ZIPs passed a CRC check. In their recorded tool arguments the first mention of the literal filename appeared at steps 19, 24, 45, 56, 57, 57, 57, 65, 81, 90 and 119. Such a reference can precede a write. A script can also build a filename indirectly.

The foundation trajectory has 69 shell requests, seven reads and two explicit writes. At steps 58 and 62 the writes saved calculation and optimization code. The last command at step 73 was still changing the search and testing alternatives. No tool argument explicitly named the ZIP. The export had no files. Its final text was a tool-call marker and the [task definition](https://github.com/google-research/ple/blob/40357c967e22240509792623c54ffd4a61e044d3/eval/dev_set.yaml) excludes text answers. The termination cause is unknown.

The [Kaggle host](https://www.kaggle.com/competitions/physical-engineerings-last-exam/discussion/771070) permits partial development runs. An empty task scores zero. The [submitted-tree check](https://github.com/rjcc/ple-clearance-audit/actions/runs/52429331769/job/162184627450) verified the original YAML and 28 usable tasks before and after local inference in a disposable Qwen copy. The stricter test job failed because it required the MCP file. The kit reported that omission as a warning.

## Controlled delivery experiment

I held the prompt, model, input contents and independent inspection fixed. In an isolated Python 3.12 task container I staged a memo, a small JSON file, and an unrelated draft. The model had to package exactly two files, retain their contents, verify the archive and reply with the word `done`. The external test reopened the ZIP, checked both names, the CRCs and each byte against the original inputs. It compared the reply after stripping surrounding whitespace. This synthetic trial uses the kit's container and relay utilities outside the official development evaluation.

| Pi version | ZIP passed | Reply passed | Relay requests | Elapsed seconds |
| --- | --- | --- | ---: | ---: |
| [Submitted starter](https://github.com/rjcc/ple-clearance-audit/actions/runs/52429871307/job/162186362685) | No | No | 10 | 509.2 |
| [Command-line packer with guidance](https://github.com/rjcc/ple-clearance-audit/actions/runs/52429871307/job/162186363353) | No | No | 7 | 212.3 |
| [One packaging tool](https://github.com/rjcc/ple-clearance-audit/actions/runs/52430793572/job/162189473338) | Yes | Yes | 1 | 134.9 |

Each row is one trial with local Qwen3-4B Q8_0 at temperature 0, seed 42. All three sessions reported completion. The [command-line version](https://github.com/rjcc/ple-clearance-audit/tree/b0f76bdf02d4984ca658af177dbf12cd504737f6) also passed the [official local smoke, MCP and cancellation tests](https://github.com/rjcc/ple-clearance-audit/actions/runs/52429647191/job/162185638103). Passing those tests did not guarantee it could deliver a ZIP.

The [packaging version](https://github.com/rjcc/ple-clearance-audit/tree/41235261a1216bdf271e9ee5cab952b59ac61270) exposes a named tool only for briefs mentioning a ZIP. The tool packages an explicit list of existing files, checks their structure, reads back the new archive and replaces the previous version only after it verifies the bytes. The revised guidance changed as well. The log counts relay requests, not model calls, and does not prove which command the model chose. The test supplied the input files. Creating the structural design, spreadsheets and justified choices remains a much harder task. No development score or gain is inferred.

## Starting with a table instead of finished files

The model had to read a CSV, sum three movements (17, −4, 6), create a JSON file and a one-line memo, ZIP the pair, and reply with exactly `done`. The inspector reopened the ZIP, checked its inventory and CRCs, verified the source CSV was unchanged, recomputed the row count and net units, checked the JSON types and compared the memo after removing line endings. The reply comparison used no trimming.

In the [first trial](https://github.com/rjcc/ple-clearance-audit/actions/runs/52432797348/job/162196294649), the package reached the last test and failed on the memo. I added a display of the synthetic memo to the verifier without changing the pass criteria. I also tried [returning short text files to the model](https://github.com/rjcc/ple-clearance-audit/tree/d2c0abf0e033faf5e4691bef736796e5cfc588a9) after reopening the ZIP. The revised tool flags duplicate JSON keys, numbers outside finite floating-point range and spreadsheets with only blank or placeholder strings.

| Instruction | Original packaging tool | With short text readback |
| --- | --- | --- |
| [Unquoted line](https://github.com/rjcc/ple-clearance-audit/blob/1d90ea902eee368ba4a9b912dd73beb87a0d2f8c/from_raw.py) | [Failed](https://github.com/rjcc/ple-clearance-audit/actions/runs/52433570687/job/162198909946) | [Failed](https://github.com/rjcc/ple-clearance-audit/actions/runs/52433570687/job/162198910046) |
| [Quoted line including the period](https://github.com/rjcc/ple-clearance-audit/blob/0b617d61c904ed907dc288b674db6996aeee57e9/from_raw.py) | [Passed](https://github.com/rjcc/ple-clearance-audit/actions/runs/52434245795/job/162201179656) | [Passed](https://github.com/rjcc/ple-clearance-audit/actions/runs/52434245795/job/162201180048) |

In all four trials the agent used five relay requests, saved the correct numbers and replied `done`. Both versions wrote `Net: 19 units` when the prompt left it unclear whether the period belonged to the memo. With explicit quotation marks, both wrote `Net: 19 units.` The requirement was clearer. There was no observed accuracy gain from showing the archived text to the model.

The [packaging version](https://github.com/rjcc/ple-clearance-audit/actions/runs/52432797348/job/162196295001) and [readback version](https://github.com/rjcc/ple-clearance-audit/actions/runs/52433570687/job/162198909576) passed all seven required test stages in our local check, including the smoke, MCP and cancellation exercises. The latter also passed 28 Python and 35 JavaScript tests. The kit correctly reported `ready = False` for each local model. These stripped test copies contain no prior dev answers.

## Separate Opus evidence

The earlier private Kaggle notebook retains execution outputs for a synthetic comparison where Opus passed 0/4 without a calculator and 3/4 with it. The [follow-up observations](https://github.com/rjcc/ple-clearance-audit/blob/0a6e5fcd74b7cb20a4d11a4305532f93bcf72518/REPLIES.md) are transcribed. The independent arithmetic check reproduced the twelve amounts and verified consistency of the 28 records. It cannot authenticate the individual requests, establish a new Opus run through Pi, or certify competition eligibility.
