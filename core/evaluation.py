"""Rules-vs-model evaluation protocol for FocusDesk.

Measures, on the same synthetic scenarios:
  * how long the rule labeling takes per scenario
  * how long a batched Random Forest prediction takes
  * how often the two approaches agree

Concordance is not accuracy on real data: the labels come from rule
logic. The report states this explicitly.
"""

import time

import numpy as np

from core import ml_engine


def run_comparison(bundle=None, n=400, seed=7):
    """Return a dict with timings and the agreement rate."""
    bundle = bundle or ml_engine.load()
    if bundle is None:
        raise FileNotFoundError("no trained model - run: python train_model.py")

    X, y = ml_engine.generate_dataset(n, seed)

    t0 = time.perf_counter()
    rule_labels = [ml_engine.label(*row) for row in X]
    rule_s = (time.perf_counter() - t0) / n

    model = bundle["model"]
    t0 = time.perf_counter()
    preds = model.predict(X)
    model_s = (time.perf_counter() - t0) / n

    agree = int(np.sum(preds == np.array(rule_labels)))
    return {
        "n": n,
        "agreement": agree,
        "agreement_rate": round(agree / n, 4),
        "divergence": n - agree,
        "rule_time_ms": round(rule_s * 1000, 4),
        "model_time_ms": round(model_s * 1000, 4),
    }
