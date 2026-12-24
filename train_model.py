"""Train the FocusDesk Random Forest and save it to models/focusdesk_rf.joblib."""

from core import ml_engine

if __name__ == "__main__":
    bundle = ml_engine.train_and_save()
    m = bundle["metrics"]
    print(f"trained on {m['n_samples']} samples ({m['n_train']} train / {m['n_test']} test)")
    print(f"accuracy     : {m['accuracy']:.4f}")
    print(f"macro F1     : {m['macro_f1']:.4f}")
    print(f"agreement(400 fresh): {m['agreement_fresh']:.4f}")
    print(f"importances  : {bundle['importances']}")
    print("saved ->", ml_engine.MODEL_PATH)
