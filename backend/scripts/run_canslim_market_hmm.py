"""Descriptive walk-forward CAN SLIM M research on the frozen FRED close file."""

import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path

import exchange_calendars as xcals
import numpy as np
import pandas as pd
from hmmlearn.hmm import GaussianHMM
from scipy.special import logsumexp

METADATA = json.loads(Path(__file__).with_name("canslim_hmm_metadata.json").read_text())
STATE_NAMES = ("calm", "choppy", "stressed")


class DiagonalHMM(GaussianHMM):
    def _do_mstep(self, stats):
        super()._do_mstep(stats)
        self.covars_ = np.maximum(np.diagonal(self.covars_, axis1=1, axis2=2), 0.001)


def read_features(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != METADATA["input"]["sha256"]:
        raise ValueError("FRED SP500 input does not match the frozen SHA-256")
    raw = pd.read_csv(path, parse_dates=["observation_date"], index_col="observation_date")["SP500"]
    start, end = (METADATA["input"][key] for key in ("start", "end"))
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    calendar = xcals.get_calendar("XNYS", start=start - pd.Timedelta(days=7),
                                  end=end + pd.Timedelta(days=7))
    sessions = calendar.sessions[(calendar.sessions >= start) & (calendar.sessions <= end)]
    close = raw.reindex(sessions)
    log_close = np.log(close.where(close.gt(0)))
    return pd.DataFrame({
        "negative_return": -log_close.diff(20),
        "realized_volatility": log_close.diff().rolling(20).std(),
    })


def fit(training, segment_ids):
    center, scale = training.mean(), training.std(ddof=0)
    if (scale <= 0).any():
        return None
    x = ((training - center) / scale).to_numpy()
    lengths = training.groupby(segment_ids.loc[training.index], sort=False).size().to_numpy()
    best = None
    for restart in range(METADATA["restarts_per_candidate_fit"]):
        model = DiagonalHMM(
            n_components=3, covariance_type="diag", random_state=METADATA["seed"] + restart,
            n_iter=200, tol=0.001, min_covar=0.001, covars_weight=1, covars_prior=0,
        )
        try:
            model.fit(x, lengths=lengths)
            trace = model.monitor_.history
            if len(trace) < 2 or not -1e-7 <= trace[-1] - trace[-2] < model.tol:
                continue
            likelihood = float(model.score(x, lengths=lengths))
            if np.isfinite(likelihood) and (best is None or likelihood > best[0]):
                best = (likelihood, model, center, scale)
        except (ValueError, FloatingPointError, np.linalg.LinAlgError):
            continue
    return best


def forward_filter(model_fit, observations):
    _, model, center, scale = model_fit
    means = model.means_
    variances = np.diagonal(model.covars_, axis1=1, axis2=2)
    ranks = [(float(mean.mean()), float(var.mean())) for mean, var in zip(means, variances)]
    if len(set(ranks)) != 3:
        return pd.DataFrame(np.nan, index=observations.index, columns=STATE_NAMES)
    order = sorted(range(3), key=ranks.__getitem__)
    x = ((observations - center) / scale).to_numpy()
    emission = -0.5 * (np.log(2 * np.pi * variances) + (x[:, None] - means) ** 2 / variances).sum(axis=2)
    with np.errstate(divide="ignore"):
        transition, start = np.log(model.transmat_), np.log(model.startprob_)
    probabilities = []
    posterior = start
    for offset, row in enumerate(emission):
        prior = start if offset == 0 else logsumexp(posterior[:, None] + transition, axis=0)
        posterior = prior + row
        posterior -= logsumexp(posterior)
        probabilities.append(np.exp(posterior[order]))
    return pd.DataFrame(probabilities, index=observations.index, columns=STATE_NAMES)


def walk_forward(features, warmup_rows=756):
    eligible = features.notna().all(axis=1)
    segments = (~eligible).cumsum()
    streak = eligible.astype(int).groupby(segments).cumsum()
    warmup_end = streak.index[streak.eq(warmup_rows)][0]
    output = pd.DataFrame(np.nan, index=features.index[features.index > warmup_end], columns=STATE_NAMES)
    refits = []
    for _, sessions in output.groupby(output.index.to_period("M")):
        days = sessions.index[eligible.loc[sessions.index]]
        if days.empty:
            continue
        training = features.loc[features.index < days[0]].dropna()
        model_fit = fit(training, segments)
        refits.append({"date": str(days[0].date()), "winning_log_likelihood": model_fit[0] if model_fit else None})
        if model_fit is None:
            continue
        for segment_id, dates in segments.loc[days].groupby(segments.loc[days]):
            prefix = features.loc[segments.eq(segment_id) & eligible & (features.index <= dates.index[-1])]
            output.loc[dates.index, list(STATE_NAMES)] = forward_filter(model_fit, prefix).loc[dates.index]
    risk = output["choppy"] + output["stressed"]
    output["risk_probability"] = risk
    output["flag"] = pd.Series(np.where(risk >= .70, "ON", "OFF"), index=output.index).where(risk.notna(), "UNKNOWN")
    return output, warmup_end, refits


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frozen_csv", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output, warmup_end, refits = walk_forward(read_features(args.frozen_csv))
    counts = output["flag"].value_counts()
    on, off, unknown = (int(counts.get(flag, 0)) for flag in ("ON", "OFF", "UNKNOWN"))
    previous = output["flag"].shift(1)
    report = {
        "metadata": METADATA,
        "warmup_end": str(warmup_end.date()),
        "evaluation_start": str(output.index[0].date()),
        "evaluation_end": str(output.index[-1].date()),
        "sessions": len(output), "on": on, "off": off, "unknown": unknown,
        "flag_share_of_all_sessions": on / len(output),
        "flag_share_of_known_sessions": on / (on + off) if on + off else None,
        "known_to_known_flag_transitions": int((output["flag"].isin(["ON", "OFF"]) & previous.isin(["ON", "OFF"]) & output["flag"].ne(previous)).sum()),
        "refits": refits,
        "dependencies": {name: importlib.metadata.version(name) for name in
                         ("exchange-calendars", "hmmlearn", "numpy", "pandas", "scipy", "scikit-learn")},
    }
    args.output.mkdir(parents=True, exist_ok=True)
    output.to_csv(args.output / "filtered.csv", float_format="%.12f")
    (args.output / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "refits"}, indent=2))


if __name__ == "__main__":
    main()
