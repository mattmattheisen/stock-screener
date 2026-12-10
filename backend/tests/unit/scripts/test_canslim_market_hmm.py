import os
from pathlib import Path

import pytest

pytest.importorskip("hmmlearn")
pytest.importorskip("exchange_calendars")

import pandas as pd

from scripts.run_canslim_market_hmm import read_features, walk_forward


@pytest.fixture(scope="module")
def frozen_sample():
    path = os.environ.get("CANSLIM_HMM_FROZEN_INPUT")
    if not path:
        pytest.skip("Set CANSLIM_HMM_FROZEN_INPUT to the privately retained FRED sample")
    return Path(path)


def test_rejects_modified_frozen_input(frozen_sample, tmp_path):
    changed = tmp_path / "changed.csv"
    changed.write_bytes(frozen_sample.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="frozen SHA-256"):
        read_features(changed)


def test_filtered_signal_has_no_future_dependency_and_missing_input_is_unknown(frozen_sample):
    features = read_features(frozen_sample).loc[:"2020-01-24"]
    short, _, _ = walk_forward(features.iloc[:-1])
    full, _, _ = walk_forward(features)
    assert full["flag"].isin(["ON", "OFF"]).any()
    pd.testing.assert_frame_equal(short, full.iloc[:-1])

    unavailable = features.copy()
    unavailable.iloc[-1] = float("nan")
    missing, _, _ = walk_forward(unavailable)
    assert missing["flag"].iloc[-1] == "UNKNOWN"
    assert pd.isna(missing["risk_probability"].iloc[-1])
