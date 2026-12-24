"""Tests for the Random Forest pipeline."""

import numpy as np

from core import ml_engine


def test_dataset_shape_and_labels():
    X, y = ml_engine.generate_dataset(200, seed=1)
    assert X.shape == (200, 4)
    assert set(np.unique(y)) <= set(ml_engine.CLASSES)


def test_label_logic():
    assert ml_engine.label(10, 45, 4, 60) == "Focus"
    assert ml_engine.label(10, 45, 0, 60) == "Idle"
    assert ml_engine.label(60, 45, 4, 60) == "Break"   # overrun
    assert ml_engine.label(10, 85, 4, 60) == "Break"   # noisy
    assert ml_engine.label(10, 45, 4, 5) == "Break"    # next block soon


def test_training_reaches_good_concordance(tmp_path):
    path = str(tmp_path / "model.joblib")
    bundle = ml_engine.train_and_save(path=path, n=600, seed=3)
    m = bundle["metrics"]
    assert m["accuracy"] >= 0.85
    assert m["agreement_fresh"] >= 0.8
    assert set(bundle["importances"]) == set(ml_engine.FEATURES)
    loaded = ml_engine.load(path)
    assert loaded["metrics"]["accuracy"] == m["accuracy"]
