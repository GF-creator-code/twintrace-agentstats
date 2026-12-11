import json

import pytest

from agentstats.load import atif_trajectory, datacurve_index, iter_atif_dir


def test_datacurve_index_requires_the_documented_shape(tmp_path):
    path = tmp_path / "trials.json"
    path.write_text(json.dumps({"scope": "v1.1", "n_trials": 1, "rows": [{"id": "a"}]}))
    doc = datacurve_index(path)
    assert doc["scope"] == "v1.1"
    assert doc["n_trials"] == 1
    bad = tmp_path / "bad.json"
    bad.write_text("[]")
    with pytest.raises(ValueError):
        datacurve_index(bad)


def test_atif_reader_and_harbor_walk(tmp_path):
    trial = tmp_path / "job" / "task-alpha__abc" / "agent"
    trial.mkdir(parents=True)
    payload = {
        "schema_version": "ATIF-v1.7",
        "steps": [{"step_id": 1, "source": "user", "message": "synthetic"}],
    }
    (trial / "trajectory.json").write_text(json.dumps(payload))
    decoy = tmp_path / "job" / "notes"
    decoy.mkdir()
    (decoy / "trajectory.json").write_text(json.dumps(payload))
    loaded = atif_trajectory(trial / "trajectory.json")
    assert loaded["schema_version"] == "ATIF-v1.7"
    found = list(iter_atif_dir(tmp_path))
    assert len(found) == 1
    assert found[0][0] == trial.parent
    broken = tmp_path / "nope.json"
    broken.write_text(json.dumps({"schema_version": 1, "steps": []}))
    with pytest.raises(ValueError):
        atif_trajectory(broken)
