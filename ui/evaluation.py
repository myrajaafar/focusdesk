"""Evaluation page: test suite, Random Forest metrics, rules-vs-model."""

import subprocess
import sys

import pandas as pd
import streamlit as st

from core import evaluation, ml_engine
from core.state import get_app


@st.cache_data(show_spinner=False)
def _comparison():
    return evaluation.run_comparison()


def page():
    app = get_app()
    st.title("Evaluation")

    bundle = app.model or ml_engine.load()
    if bundle is None:
        st.warning("No trained model found.")
        if st.button("Train the Random Forest now"):
            app.model = ml_engine.train_and_save()
            st.rerun()
        return

    m = bundle["metrics"]

    # -------------------------------------------------- key numbers
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Test accuracy", f"{m['accuracy'] * 100:.2f} %")
    k2.metric("Macro F1", f"{m['macro_f1']:.4f}")
    k3.metric("Rows (train / test)", f"{m['n_train']} / {m['n_test']}")
    k4.metric("Training time", f"{m['train_seconds']:.3f} s")

    st.caption(
        "Labels come from rule logic, so these numbers measure how well the "
        "Random Forest reproduces the rules (concordance) - not accuracy on "
        "real user data."
    )

    left, right = st.columns(2)

    with left:
        st.subheader("Confusion matrix")
        cm = pd.DataFrame(
            m["confusion_matrix"],
            index=[f"real {c}" for c in ml_engine.CLASSES],
            columns=[f"pred {c}" for c in ml_engine.CLASSES],
        )
        st.dataframe(cm, width="stretch")

    with right:
        st.subheader("Feature importances")
        st.bar_chart(pd.Series(bundle["importances"]).sort_values(ascending=False))

    # ------------------------------------------- rules vs the model
    st.subheader("Rules vs Random Forest")
    try:
        cmp = _comparison()
    except FileNotFoundError as e:
        st.error(str(e))
        return
    t1, t2, t3 = st.columns(3)
    t1.metric("Agreement", f"{cmp['agreement']} / {cmp['n']}")
    t2.metric("Divergence", f"{cmp['divergence']} scenarios")
    t3.metric("Time per scenario (ms)",
              f"{cmp['rule_time_ms']:.4f} / {cmp['model_time_ms']:.4f}",
              help="rules / Random Forest")
    st.caption(
        f"Both approaches evaluated on the same {cmp['n']} fresh synthetic "
        f"scenarios - agreement {cmp['agreement_rate'] * 100:.0f} %. Divergences "
        "are the interesting cases: they show where the learned model and the "
        "explicit rules disagree."
    )

    # -------------------------------------------------- test suite
    st.subheader("Automated test suite")
    if st.button("Run pytest"):
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--no-header"],
            capture_output=True, text=True, cwd=str(app.root_dir), timeout=300)
        out = (proc.stdout + proc.stderr).strip()
        if proc.returncode == 0:
            st.success(out.splitlines()[-1] if out else "all tests passed")
        else:
            st.error("```" + out[-3000:] + "```")
        st.code(out)
