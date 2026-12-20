"""Train the baseline and the confidence-aware model, and run the novelty
evaluation (RQ1-RQ4).

Data protocol (no test leakage):
  * 20% held-out TEST split, identical to the original baseline
    (stratified, random_state=42).
  * The remaining 80% is split again: 80% TRAIN / 20% VALIDATION.
  * The deployed model is fit on TRAIN; the review threshold is chosen on
    VALIDATION; every reported number comes from TEST.
  * The original baseline (fit on the full 80%) is retrained for comparison.

Usage:
  python -m airline_ml.train --data ../dataset/train.csv --out models/ --reports reports/
  python -m airline_ml.train --fast   # Docker build: skip baseline/SHAP study
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split

from .novelty import SatisfactionModel, select_confidence_threshold, selective_metrics
from .preprocessing import (
    RAW_FEATURES,
    SERVICE_FEATURES,
    encode_training_frame,
    load_dataset,
    raw_feature_of,
)

SEED = 42


def split_data(X: pd.DataFrame, y: pd.Series):
    X_trval, X_test, y_trval, y_test = train_test_split(
        X, y, test_size=0.2, random_state=SEED, stratify=y
    )
    X_train, X_val, y_train, y_val = train_test_split(
        X_trval, y_trval, test_size=0.2, random_state=SEED, stratify=y_trval
    )
    return X_trval, y_trval, X_train, y_train, X_val, y_val, X_test, y_test


def make_forest(n_estimators: int = 200) -> RandomForestClassifier:
    # Same hyper-parameters as the semester baseline.
    return RandomForestClassifier(n_estimators=n_estimators, random_state=SEED, n_jobs=-1)


def classification_metrics(y_true, y_prob) -> dict[str, float]:
    y_pred = (y_prob >= 0.5).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred).ravel()
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred)),
        "recall": float(recall_score(y_true, y_pred)),
        "f1": float(f1_score(y_true, y_pred)),
        "roc_auc": float(roc_auc_score(y_true, y_prob)),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def frame_to_passengers(X: pd.DataFrame) -> list[dict]:
    """Rebuild raw passenger dicts from encoded rows (for what-if study)."""
    passengers = []
    for _, r in X.iterrows():
        p = {f: float(r[f]) for f in RAW_FEATURES if f in X.columns}
        p["Gender"] = "Male" if r.get("Gender_Male", 0) else "Female"
        p["Customer Type"] = (
            "disloyal Customer" if r.get("Customer Type_disloyal Customer", 0) else "Loyal Customer"
        )
        p["Type of Travel"] = (
            "Personal Travel" if r.get("Type of Travel_Personal Travel", 0) else "Business travel"
        )
        if r.get("Class_Eco", 0):
            p["Class"] = "Eco"
        elif r.get("Class_Eco Plus", 0):
            p["Class"] = "Eco Plus"
        else:
            p["Class"] = "Business"
        passengers.append(p)
    return passengers


def shap_study(wrapper: SatisfactionModel, X_test: pd.DataFrame, n: int, seed: int = SEED):
    """RQ2: compare mean |SHAP| ranking with impurity feature importance."""
    from scipy.stats import spearmanr

    sample = X_test.sample(n=min(n, len(X_test)), random_state=seed)
    t0 = time.perf_counter()
    values = np.asarray(wrapper.explainer.shap_values(sample, check_additivity=False))
    seconds = time.perf_counter() - t0
    contrib = values[:, :, 1] if values.ndim == 3 else values

    cols = list(X_test.columns)
    shap_imp = pd.Series(np.abs(contrib).mean(axis=0), index=cols)
    rf_imp = pd.Series(wrapper.model.feature_importances_, index=cols)
    shap_raw = shap_imp.groupby([raw_feature_of(c) for c in cols]).sum()
    rf_raw = rf_imp.groupby([raw_feature_of(c) for c in cols]).sum()
    shap_raw = shap_raw.sort_values(ascending=False)
    rf_raw = rf_raw.reindex(shap_raw.index)  # align both series feature-by-feature

    rho, p_value = spearmanr(shap_raw.to_numpy(), rf_raw.to_numpy())
    top10_overlap = len(set(shap_raw.index[:10]) & set(rf_raw.sort_values(ascending=False).index[:10]))

    # additivity check: base + sum(SHAP) == predicted probability
    base = float(np.ravel(wrapper.explainer.expected_value)[1])
    recon = base + contrib.sum(axis=1)
    probs = wrapper.model.predict_proba(sample)[:, 1]
    return {
        "n_explained": int(len(sample)),
        "seconds_per_explanation": seconds / len(sample),
        "spearman_rho_shap_vs_impurity": float(rho),
        "spearman_p_value": float(p_value),
        "top10_overlap": int(top10_overlap),
        "max_additivity_error": float(np.max(np.abs(recon - probs))),
        "global_mean_abs_shap": {k: float(v) for k, v in shap_raw.items()},
        "impurity_importance": {k: float(v) for k, v in rf_raw.sort_values(ascending=False).items()},
    }


def whatif_study(wrapper: SatisfactionModel, X_test: pd.DataFrame, n: int, max_step: int = 2):
    """RQ4: probability change under feasible service-rating changes."""
    probs = wrapper.model.predict_proba(X_test)[:, 1]
    dissat = X_test[probs < 0.5].sample(
        n=min(n, int((probs < 0.5).sum())), random_state=SEED
    )
    passengers = frame_to_passengers(dissat)

    per_feature: dict[str, list[float]] = {f: [] for f in SERVICE_FEATURES}
    rows, owners = [], []
    for i, p in enumerate(passengers):
        for f in SERVICE_FEATURES:
            if 1 <= p[f] <= 4:  # feasible +1 change
                row = dict(p)
                row[f] = p[f] + 1
                rows.append(row)
                owners.append((i, f))
    base = wrapper._prob_satisfied(passengers)
    new = wrapper._prob_satisfied(rows)
    for (i, f), pn in zip(owners, new):
        per_feature[f].append(float(pn - base[i]))

    best_single, best_plan, flips_single, flips_plan = [], [], 0, 0
    for p in passengers:
        rec = wrapper.recommend(p, max_step=max_step, top_n=1, max_changes=2)
        b = rec["base_probability"]
        s = rec["single_changes"][0]["simulated_probability"] if rec["single_changes"] else b
        pl = rec["plan"]["simulated_probability"] if rec["plan"] else b
        best_single.append(s - b)
        best_plan.append(pl - b)
        flips_single += int(s >= 0.5)
        flips_plan += int(pl >= 0.5)

    n_p = len(passengers)
    return {
        "n_passengers_predicted_dissatisfied": n_p,
        "max_step": max_step,
        "mean_delta_plus_one_by_feature": {
            f: (float(np.mean(v)) if v else 0.0) for f, v in per_feature.items()
        },
        "mean_best_single_change_delta": float(np.mean(best_single)),
        "median_best_single_change_delta": float(np.median(best_single)),
        "mean_best_two_change_plan_delta": float(np.mean(best_plan)),
        "share_flipped_by_best_single_change": flips_single / n_p,
        "share_flipped_by_best_two_change_plan": flips_plan / n_p,
    }


def save_figures(report: dict, val_conf, val_correct, test_conf, test_correct, out: Path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out.mkdir(parents=True, exist_ok=True)

    # coverage / error curve
    taus = np.round(np.arange(0.50, 1.0001, 0.01), 2)
    fig, ax = plt.subplots(figsize=(7, 4.2))
    for name, conf, corr in [("validation", val_conf, val_correct), ("test", test_conf, test_correct)]:
        cov = [selective_metrics(conf, corr, t)["coverage"] for t in taus]
        err = [selective_metrics(conf, corr, t)["unflagged_error"] for t in taus]
        ax.plot(cov, np.array(err) * 100, label=name)
    thr = report["confidence"]["selected_on_validation"]
    ax.scatter([report["confidence"]["test"]["coverage"]],
               [report["confidence"]["test"]["unflagged_error"] * 100],
               color="red", zorder=5, label=f"selected threshold = {thr['threshold']:.2f}")
    ax.set_xlabel("Coverage (share of predictions not flagged)")
    ax.set_ylabel("Error among unflagged predictions (%)")
    ax.set_title("Confidence-aware review rule: coverage vs. error")
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out / "confidence_coverage.png", dpi=150)
    plt.close(fig)

    if "shap" in report:
        s = pd.Series(report["shap"]["global_mean_abs_shap"]).head(12)[::-1]
        r = pd.Series(report["shap"]["impurity_importance"])
        r = (r / r.sum())[s.index]
        s_norm = s / pd.Series(report["shap"]["global_mean_abs_shap"]).sum()
        fig, ax = plt.subplots(figsize=(8, 5.5))
        y = np.arange(len(s))
        ax.barh(y + 0.2, s_norm.values, height=0.4, label="mean |SHAP| (normalised)")
        ax.barh(y - 0.2, r.values, height=0.4, label="RF impurity importance")
        ax.set_yticks(y, s.index)
        ax.set_title("Global SHAP importance vs. Random Forest importance")
        ax.legend()
        fig.tight_layout()
        fig.savefig(out / "shap_vs_impurity.png", dpi=150)
        plt.close(fig)

    if "what_if" in report:
        d = pd.Series(report["what_if"]["mean_delta_plus_one_by_feature"]).sort_values()
        fig, ax = plt.subplots(figsize=(8, 5.5))
        ax.barh(d.index, d.values * 100, color="teal")
        ax.set_xlabel("Mean change in P(satisfied), percentage points")
        ax.set_title("What-if: +1 rating on predicted-dissatisfied test passengers")
        fig.tight_layout()
        fig.savefig(out / "whatif_plus_one.png", dpi=150)
        plt.close(fig)


def main(argv=None):
    here = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", default=str(here.parent / "dataset" / "train.csv"))
    parser.add_argument("--out", default=str(here / "models"))
    parser.add_argument("--reports", default=str(here / "reports"))
    parser.add_argument("--target-error", type=float, default=0.01,
                        help="max error allowed among unflagged validation predictions")
    parser.add_argument("--n-estimators", type=int, default=200)
    parser.add_argument("--shap-samples", type=int, default=300)
    parser.add_argument("--whatif-samples", type=int, default=500)
    parser.add_argument("--fast", action="store_true",
                        help="train + threshold only (used inside the Docker build)")
    args = parser.parse_args(argv)

    t_start = time.perf_counter()
    df = load_dataset(args.data)
    X, y, median = encode_training_frame(df)
    X_trval, y_trval, X_train, y_train, X_val, y_val, X_test, y_test = split_data(X, y)
    print(f"rows={len(df)} train={len(X_train)} val={len(X_val)} test={len(X_test)}")

    report: dict = {
        "dataset": {
            "rows": int(len(df)),
            "features": int(X.shape[1]),
            "positive_rate": float(y.mean()),
            "split": {"train": len(X_train), "validation": len(X_val), "test": len(X_test)},
        }
    }

    # ---- RQ1 baseline (original protocol: fit on full 80%) -----------------
    if not args.fast:
        baseline = make_forest(args.n_estimators).fit(X_trval, y_trval)
        report["baseline_test"] = classification_metrics(y_test, baseline.predict_proba(X_test)[:, 1])
        print("baseline test:", {k: round(v, 4) for k, v in report["baseline_test"].items() if k != "confusion_matrix"})
        del baseline

    # ---- deployed model (fit on TRAIN only) -------------------------------
    model = make_forest(args.n_estimators).fit(X_train, y_train)
    val_prob = model.predict_proba(X_val)[:, 1]
    test_prob = model.predict_proba(X_test)[:, 1]
    report["proposed_test"] = classification_metrics(y_test, test_prob)
    print("proposed test:", {k: round(v, 4) for k, v in report["proposed_test"].items() if k != "confusion_matrix"})

    # ---- RQ3 confidence threshold chosen on VALIDATION ---------------------
    val_conf = np.maximum(val_prob, 1 - val_prob)
    val_correct = (val_prob >= 0.5).astype(int) == y_val.values
    chosen = select_confidence_threshold(val_conf, val_correct, args.target_error)
    test_conf = np.maximum(test_prob, 1 - test_prob)
    test_correct = (test_prob >= 0.5).astype(int) == y_test.values
    report["confidence"] = {
        "rule": "flag for review when max class probability < threshold",
        "selected_on_validation": chosen,
        "validation": selective_metrics(val_conf, val_correct, chosen["threshold"]),
        "test": selective_metrics(test_conf, test_correct, chosen["threshold"]),
    }
    print("threshold:", chosen)
    print("test selective:", report["confidence"]["test"])

    wrapper = SatisfactionModel(
        model=model,
        feature_columns=list(X.columns),
        arrival_delay_median=median,
        confidence_threshold=chosen["threshold"],
        metadata={
            "trained_on_rows": int(len(X_train)),
            "test_accuracy": report["proposed_test"]["accuracy"],
            "test_roc_auc": report["proposed_test"]["roc_auc"],
            "threshold_target_error": args.target_error,
            "test_coverage": report["confidence"]["test"]["coverage"],
            "test_unflagged_error": report["confidence"]["test"]["unflagged_error"],
        },
    )

    if not args.fast:
        report["shap"] = shap_study(wrapper, X_test, args.shap_samples)
        print("shap:", {k: v for k, v in report["shap"].items() if not isinstance(v, dict)})
        report["what_if"] = whatif_study(wrapper, X_test, args.whatif_samples)
        print("what-if:", {k: v for k, v in report["what_if"].items() if not isinstance(v, dict)})

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    bundle = {
        "model": model,
        "feature_columns": list(X.columns),
        "arrival_delay_median": median,
        "confidence_threshold": chosen["threshold"],
        "metadata": wrapper.metadata,
    }
    joblib.dump(bundle, out / "airline_rf_model.joblib", compress=3)
    print("model saved to", out / "airline_rf_model.joblib")

    reports = Path(args.reports)
    reports.mkdir(parents=True, exist_ok=True)
    report["runtime_seconds"] = time.perf_counter() - t_start
    name = "novelty_metrics_fast.json" if args.fast else "novelty_metrics.json"
    (reports / name).write_text(json.dumps(report, indent=2))
    if not args.fast:
        save_figures(report, val_conf, val_correct, test_conf, test_correct, reports)
    print("report saved to", reports / name)


if __name__ == "__main__":
    main()
