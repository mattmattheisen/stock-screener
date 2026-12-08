"""Fit a two-state CANSLIM market HMM and export filtered holdout probabilities."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.tsa.regime_switching.markov_regression import MarkovRegression

DATE_COLUMN = "date"
MIN_TRAIN_ROWS = 252


def make_features(history: pd.DataFrame) -> pd.DataFrame:
    close = history["close"]
    if not np.isfinite(close).all() or (close <= 0).any():
        raise ValueError("Benchmark closes must be finite and positive")
    log_price = np.log(close)
    features = pd.DataFrame({
        "negative_return": -log_price.diff(20),
        "realized_volatility": log_price.diff().rolling(20).std(),
    })
    if "breadth" in history:
        breadth = history["breadth"]
        if not breadth.between(0, 1).all():
            raise ValueError("Breadth must be a finite fraction between 0 and 1")
        features["weak_breadth"] = 1 - breadth
    return features


def add_comparison(result: pd.DataFrame, history: pd.DataFrame) -> None:
    if "market_state" in history:
        result["market_state"] = history["market_state"]


def run() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("history", type=Path)
    parser.add_argument("--train-through", required=True, type=pd.Timestamp)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    history = pd.read_csv(args.history, index_col=DATE_COLUMN, parse_dates=[DATE_COLUMN])
    if not isinstance(history.index, pd.DatetimeIndex) or history.index.hasnans:
        parser.error(f"{DATE_COLUMN} must contain valid dates")
    if history.index.has_duplicates or not history.index.is_monotonic_increasing:
        parser.error("Input dates must be unique and in ascending order")

    try:
        features = make_features(history).replace([np.inf, -np.inf], np.nan)
        start = features.dropna().index.min()
        features = features.loc[start:] if pd.notna(start) else features.iloc[:0]
        if features.isna().any().any():
            raise ValueError("Missing or invalid feature values after the initial warm-up period")
        training = features.loc[:args.train_through]
        if len(training) < MIN_TRAIN_ROWS or len(training) == len(features):
            raise ValueError(f"Need at least {MIN_TRAIN_ROWS} training rows and one holdout row")
        scale = training.std(ddof=0)
        if (scale == 0).any():
            raise ValueError("Training features must have nonzero variance")

        # Orient each feature so that higher values indicate higher stress.
        stress = ((features - training.mean()) / scale).mean(axis=1)
        train_score = stress.iloc[:len(training)].to_numpy()
        training_model = MarkovRegression(train_score, k_regimes=2)
        start_params = training_model.start_params
        for state, quantile in enumerate((0.25, 0.75)):
            position = training_model.param_names.index(f"const[{state}]")
            start_params[position] = np.quantile(train_score, quantile)
        fit = training_model.fit(start_params=start_params, maxiter=500, disp=False)
        if not fit.mle_retvals["converged"] or not np.isfinite(fit.params).all():
            raise ValueError("HMM fit failed to converge")

        means = [fit.params[training_model.param_names.index(f"const[{i}]")] for i in range(2)]
        if abs(means[0] - means[1]) < 1e-3:
            raise ValueError("HMM did not separate the two states")
        stress_state = int(np.argmax(means))
        model = MarkovRegression(stress.to_numpy(), k_regimes=2)
        probability = model.filter(fit.params).filtered_marginal_probabilities[:, stress_state]
        result = pd.DataFrame(
            {"stress_score": stress, "hmm_stress_probability": probability}, index=features.index
        ).iloc[len(training):]
        if not np.isfinite(result.to_numpy()).all():
            raise ValueError("HMM produced invalid holdout estimates")
    except (KeyError, ValueError, np.linalg.LinAlgError) as exc:
        parser.error(str(exc))

    # Write only the holdout. In-sample parameters were estimated using the full training block.
    add_comparison(result, history)
    result.to_csv(args.output, float_format="%.8f")


if __name__ == "__main__":
    run()
