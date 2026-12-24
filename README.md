# The Missing 120 mm

Figures for the Kaggle PLE entry. Licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) by Robert J. Chen. See the [reproducible analysis](https://github.com/rjcc/ple-clearance-audit/tree/audit) for run provenance, limitations and tests.

![Cross aisle with two 60 mm panels](cover.png)

![All 29 development outcomes](01-failures.png)

![Pi, tool relay and experimental branches](02-architecture.png)

![Mean score vs dollar cost for six models](03-cost.png)

## Supplement

![Expected gain under perfect pair selection at fixed retry counts](retry-budget.png)

[Published rewards](https://github.com/NielsRogge/harbor-hf-jobs/blob/20ac2ffd2d1b90e51ede54630d1c822440e68c1b/docs/HANDOFF.md#L638-L1148) from Hugging Face, dataset 9ca4de8. The chart shows an upper bound with a perfect reviewer, not an achieved score. Both training and evaluation use the same 29 task IDs. Each test model's entire family is excluded from the ranking.

Use Python 3.12 with Pillow 13.0 and a local Windows fonts directory containing Segoe UI, Consolas and Georgia. From this figures branch, pass the [analysis script](https://github.com/rjcc/ple-clearance-audit/blob/661eec71f0f9c3cd6f2e13d0056f11e2da4112ec/retries.py), the [submitted manifest](https://github.com/rjcc/ple-clearance-audit/blob/1d04b5c5b6c3aaee46f81683939be5dfc9a80082/artifacts/manifest.json) and the exact public HANDOFF.md linked above.

```sh
python plot_retries.py ../study/retries.py ../entry/artifacts/manifest.json ../HANDOFF.md
```

The optional fourth argument selects a different local directory containing the same fonts.
