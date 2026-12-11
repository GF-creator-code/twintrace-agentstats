import json

import pytest

from twintrace.pipeline.ingest import list_trial_dirs, load_datacurve_index


def test_index_and_trial_dirs(tmp_path):
    index = tmp_path / "trials.json"
    index.write_text(json.dumps({"scope": "demo", "n_trials": 2, "rows": []}))
    loaded = load_datacurve_index(index)
    assert loaded["n_trials"] == 2
    assert loaded["rows"] == []
    trial = tmp_path / "raw" / "task-alpha__abc" / "agent"
    trial.mkdir(parents=True)
    (trial / "trajectory.json").write_text("{}")
    (tmp_path / "raw" / "trajectory.json").write_text("{}")
    found = list_trial_dirs(tmp_path / "raw")
    assert found == [trial.parent]
    assert list_trial_dirs(tmp_path / "missing") == []
    bad = tmp_path / "bad.json"
    bad.write_text('{"scope": "x"}')
    with pytest.raises(ValueError):
        load_datacurve_index(bad)
