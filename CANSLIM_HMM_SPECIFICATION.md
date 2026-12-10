# CAN SLIM market direction HMM specification

Version `0.1.0-research`. Approved on December 8, 2026 for descriptive research. The scope
is the broad-market M signal.
Any change after results requires a new version and a fresh holdout.

- Use the FRED SP500 daily close on completed U.S. trading sessions, with
  the frozen sample running from December 8, 2016 through December 7, 2026.
  The metadata pins the original CSV by SHA-256. Inputs are
  negative 20-session log return and the sample standard deviation of the
  last 20 daily log returns. Standardize with the expanding training window
  only. Missing required closes, missing expected sessions within the feature
  window, or a stale close for the latest completed session yield UNKNOWN.
  No filling gaps. An invalid fit also yields UNKNOWN.
- Use state-specific diagonal Gaussian emissions. Fix three states before fitting,
  with 756 consecutive eligible feature rows for warm-up.
- Refit at the first eligible session of each calendar month using data
  through the preceding session, then forward-filter daily with that fit.
  Preserve gaps as boundaries between consecutive training segments. Use ten
  random EM initializations with seed 1729 and retain the highest-likelihood
  converged fit, breaking exact ties by restart order. Log the seed, restart
  count, winning likelihood and dependency versions.
  Require exact offline rerun output with identical inputs and dependencies.
- Rank states by the average of the two fitted standardized stress-oriented
  emission means as calm, choppy and stressed. Break ties by average
  variance, otherwise emit UNKNOWN. Report all three filtered probabilities
  and use the sum of choppy and stressed probabilities for the risk flag. The locked stressed-market flag is p ≥ 0.70 and is
  first available for next-session decisions. Store the raw probability.
- Descriptive only. Treat the entire evaluation window as previously reviewed
  exploratory exposure and report the share of eligible sessions flagged,
  with UNKNOWN counted separately. The repository contains prospective snapshot code and
  models but no verified linked point-in-time archive of M, candidates and
  breakout outcomes. Report regime coverage and transitions. If historical
  M records become available, show agreement descriptively. A separate
  study with a verified linked archive is required to measure breakout
  success or activate the filter.

## Research log

**Exploratory, pre-specification.** The first index-only single-cutoff runs
used training through 2019 and through 2020. The former flagged stress in
2022, and the latter produced a peak 2022 probability below 0.01%. The
observed training sensitivity influenced the decision to require expanding
refits, a fixed three-state model and the combined choppy-plus-stressed
flag so an isolated crash state does not alone determine the flag. The same index
return and volatility inputs were retained. The new emission specification,
warm-up and probability threshold were not tried on walk-forward results.
Treat previously reviewed periods as exploratory exposure and require a
prospectively frozen holdout for confirmation.
