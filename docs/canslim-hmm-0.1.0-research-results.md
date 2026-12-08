# CAN SLIM M HMM 0.1.0-research

The entire evaluation window is previously reviewed exploratory exposure.
This descriptive run estimates how often the flag fires. It provides no
evidence about breakout success or incremental value over the existing M
signal. There is no linked, verified point-in-time outcome archive for
this window.

| Descriptive result | Value |
|---|---:|
| Evaluation window | January 10, 2020 to December 7, 2026 |
| Completed trading sessions | 1,736 |
| Flag on | 1,055 |
| Flag off | 681 |
| Unknown | 0 |
| Share of sessions with flag on | 60.77% |
| On/off transitions | 39 |
| Successful monthly refits | 84 |

The approved flag is the sum of the filtered choppy and stressed
probabilities at least 0.70. It is first available for the next trading
session. The 756-session warm-up ended January 9, 2020.

The frozen FRED SP500 source runs from December 8, 2016 to December 7,
2026. The runner rejects an input whose SHA-256 differs from the digest
in its metadata. Two offline runs produced byte-identical filtered CSV
and report JSON. The targeted tests passed checks for a modified input
file, no change in earlier probabilities when appending observations,
and UNKNOWN when the current required input is missing.

Reproduce from the repository's `backend` directory using the retained
CSV and the pinned research dependencies:

```sh
python -m pip install -r requirements-canslim-hmm-research.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.run_canslim_market_hmm \
  /path/to/FRED_SP500_2016-12-08_to_2026-12-07.csv --output /tmp/canslim-hmm
```

[Machine-readable run output and monthly fit likelihoods](canslim-hmm-0.1.0-research-results.json)
