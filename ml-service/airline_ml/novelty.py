"""Novel contribution: explainable, confidence-aware prediction with a
what-if service-improvement simulator.

A. Individual explanation  -> SHAP TreeExplainer values per passenger.
B. Confidence-aware output -> a review threshold chosen on validation data.
C. What-if simulator       -> re-score the passenger with changed service
                              ratings and rank feasible improvements.

What-if results are estimates from the trained model, not causal effects.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import product
from typing import Any, Mapping

import numpy as np
import pandas as pd

from .preprocessing import (
    CLASS_LABELS,
    RATING_MAX,
    SERVICE_FEATURES,
    InputValidationError,
    encode_passengers,
    raw_feature_of,
    validate_passenger,
)

WHAT_IF_DISCLAIMER = (
    "Model-based what-if estimate. It shows how the trained model's predicted "
    "probability changes, not a proven causal effect on a real passenger."
)
CONFIDENCE_NOTE = (
    "Confidence is the model's highest class probability. Probabilities are "
    "not guaranteed to be perfectly calibrated."
)


# --------------------------------------------------------------------------
# B. Confidence threshold selected on validation data
# --------------------------------------------------------------------------
def select_confidence_threshold(
    confidence: np.ndarray,
    correct: np.ndarray,
    target_error: float = 0.01,
    candidates: np.ndarray | None = None,
) -> dict[str, float]:
    """Pick the lowest threshold whose unflagged error is <= ``target_error``.

    Must be called with VALIDATION predictions only; the test set is kept for
    the final report. Lower thresholds flag fewer cases, so the smallest
    threshold meeting the error target keeps the most cases automated.
    """
    confidence = np.asarray(confidence, dtype=float)
    correct = np.asarray(correct, dtype=bool)
    if candidates is None:
        candidates = np.round(np.arange(0.50, 1.0001, 0.01), 2)

    best = None
    for tau in candidates:
        kept = confidence >= tau
        if not kept.any():
            continue
        error = 1.0 - correct[kept].mean()
        if error <= target_error:
            best = {
                "threshold": float(tau),
                "coverage": float(kept.mean()),
                "unflagged_error": float(error),
            }
            break
    if best is None:  # target unreachable: flag everything below the max
        tau = float(candidates[-1])
        kept = confidence >= tau
        best = {
            "threshold": tau,
            "coverage": float(kept.mean()),
            "unflagged_error": float(1.0 - correct[kept].mean()) if kept.any() else 0.0,
        }
    best["target_error"] = float(target_error)
    return best


def selective_metrics(
    confidence: np.ndarray, correct: np.ndarray, threshold: float
) -> dict[str, float]:
    """Coverage / error trade-off of the review rule on any split."""
    confidence = np.asarray(confidence, dtype=float)
    correct = np.asarray(correct, dtype=bool)
    kept = confidence >= threshold
    flagged = ~kept
    return {
        "threshold": float(threshold),
        "coverage": float(kept.mean()),
        "flagged_rate": float(flagged.mean()),
        "overall_error": float(1.0 - correct.mean()),
        "unflagged_error": float(1.0 - correct[kept].mean()) if kept.any() else 0.0,
        "flagged_error": float(1.0 - correct[flagged].mean()) if flagged.any() else 0.0,
        "errors_caught_by_flag": float((~correct & flagged).sum() / max((~correct).sum(), 1)),
    }


# --------------------------------------------------------------------------
# Model wrapper used by the API
# --------------------------------------------------------------------------
@dataclass
class SatisfactionModel:
    model: Any
    feature_columns: list[str]
    arrival_delay_median: float
    confidence_threshold: float = 0.80
    metadata: dict[str, Any] = field(default_factory=dict)
    _explainer: Any = field(default=None, init=False, repr=False)

    # ---------------------------- loading ----------------------------------
    @classmethod
    def from_bundle(cls, bundle: Mapping[str, Any]) -> "SatisfactionModel":
        return cls(
            model=bundle["model"],
            feature_columns=list(bundle["feature_columns"]),
            arrival_delay_median=float(bundle["arrival_delay_median"]),
            confidence_threshold=float(bundle.get("confidence_threshold", 0.80)),
            metadata=dict(bundle.get("metadata", {})),
        )

    @property
    def explainer(self):
        if self._explainer is None:
            import shap  # imported lazily: heavy dependency

            self._explainer = shap.TreeExplainer(self.model)
        return self._explainer

    # ---------------------------- helpers ----------------------------------
    def _encode(self, passengers: list[Mapping[str, Any]]) -> pd.DataFrame:
        return encode_passengers(
            passengers, self.feature_columns, self.arrival_delay_median
        )

    def _prob_satisfied(self, passengers: list[Mapping[str, Any]]) -> np.ndarray:
        return self.model.predict_proba(self._encode(passengers))[:, 1]

    # ------------------------- A + B: predict ------------------------------
    def predict(self, data: Any) -> dict[str, Any]:
        passenger = validate_passenger(data)
        p_sat = float(self._prob_satisfied([passenger])[0])
        prediction = int(p_sat >= 0.5)
        confidence = max(p_sat, 1.0 - p_sat)
        needs_review = confidence < self.confidence_threshold
        return {
            "prediction": prediction,
            "satisfaction": CLASS_LABELS[prediction],
            "probabilities": {
                "neutral_or_dissatisfied": 1.0 - p_sat,
                "satisfied": p_sat,
            },
            "confidence": {
                "score": confidence,
                "threshold": self.confidence_threshold,
                "needs_review": needs_review,
                "level": "low" if needs_review else "high",
                "message": (
                    "Low confidence: review this prediction before acting on it."
                    if needs_review
                    else "Confidence meets the validation-selected threshold."
                ),
                "note": CONFIDENCE_NOTE,
            },
        }

    def explain(self, data: Any, top_k: int = 6) -> dict[str, Any]:
        """SHAP contributions toward 'Satisfied', grouped by raw feature."""
        passenger = validate_passenger(data)
        X = self._encode([passenger])
        values = self.explainer.shap_values(X, check_additivity=False)
        values = np.asarray(values)
        # shap returns (n, features, classes) for sklearn forests.
        if values.ndim == 3:
            contrib = values[0, :, 1]
        elif isinstance(values, list):  # pragma: no cover - older shap
            contrib = np.asarray(values[1])[0]
        else:  # pragma: no cover
            contrib = values[0]
        base = self.explainer.expected_value
        base_value = float(np.ravel(base)[1] if np.size(base) > 1 else base)

        grouped: dict[str, float] = {}
        for column, value in zip(self.feature_columns, contrib):
            raw = raw_feature_of(column)
            grouped[raw] = grouped.get(raw, 0.0) + float(value)

        prediction = int(self._prob_satisfied([passenger])[0] >= 0.5)
        sign = 1 if prediction == 1 else -1
        items = [
            {
                "feature": f,
                "value": passenger.get(f),
                "shap_value": v,
                "direction": "towards satisfied" if v > 0 else "towards dissatisfied",
            }
            for f, v in grouped.items()
        ]
        supporting = sorted(
            (i for i in items if sign * i["shap_value"] > 0),
            key=lambda i: abs(i["shap_value"]), reverse=True,
        )[:top_k]
        opposing = sorted(
            (i for i in items if sign * i["shap_value"] < 0),
            key=lambda i: abs(i["shap_value"]), reverse=True,
        )[:top_k]
        return {
            "method": "SHAP TreeExplainer (contributions to P(satisfied))",
            "base_value": base_value,
            "predicted_value": base_value + float(sum(grouped.values())),
            "supporting": supporting,
            "opposing": opposing,
            "all_contributions": sorted(
                items, key=lambda i: abs(i["shap_value"]), reverse=True
            ),
        }

    # ------------------------- C: what-if ---------------------------------
    def what_if(self, data: Any, changes: Any) -> dict[str, Any]:
        passenger = validate_passenger(data)
        if not isinstance(changes, Mapping) or not changes:
            raise InputValidationError("'changes' must be a non-empty object.")
        simulated = dict(passenger)
        applied = []
        for feature, value in changes.items():
            if feature not in SERVICE_FEATURES:
                raise InputValidationError(
                    f"'{feature}' is not an adjustable service rating."
                )
            try:
                new_value = int(value)
            except (TypeError, ValueError) as exc:
                raise InputValidationError(f"'{feature}' must be 1 to 5.") from exc
            if new_value != value or not 1 <= new_value <= RATING_MAX:
                raise InputValidationError(f"'{feature}' must be a whole rating 1 to 5.")
            applied.append({"feature": feature, "from": passenger[feature], "to": new_value})
            simulated[feature] = float(new_value)

        before, after = self._prob_satisfied([passenger, simulated])
        return {
            "original": self._summary(float(before)),
            "simulated": self._summary(float(after)),
            "changes": applied,
            "probability_change": float(after - before),
            "class_changed": int(before >= 0.5) != int(after >= 0.5),
            "disclaimer": WHAT_IF_DISCLAIMER,
        }

    def recommend(
        self,
        data: Any,
        max_step: int = 2,
        top_n: int = 5,
        max_changes: int = 2,
        features: list[str] | None = None,
    ) -> dict[str, Any]:
        """Rank feasible service-rating improvements by predicted gain.

        Constraints: only service ratings change; ratings of 0 (not
        applicable) are left alone; each rating rises by at most ``max_step``
        and never above 5. A greedy plan combining up to ``max_changes``
        single improvements is also returned.
        """
        passenger = validate_passenger(data)
        if not 1 <= int(max_step) <= 4:
            raise InputValidationError("'max_step' must be between 1 and 4.")
        if not 1 <= int(max_changes) <= 4:
            raise InputValidationError("'max_changes' must be between 1 and 4.")
        features = features or SERVICE_FEATURES
        for f in features:
            if f not in SERVICE_FEATURES:
                raise InputValidationError(f"'{f}' is not an adjustable service rating.")

        base_p = float(self._prob_satisfied([passenger])[0])

        candidates: list[tuple[str, int]] = []
        for f in features:
            current = int(passenger[f])
            if current == 0:
                continue
            for new in range(current + 1, min(RATING_MAX, current + max_step) + 1):
                candidates.append((f, new))

        if not candidates:
            return {
                "base_probability": base_p,
                "single_changes": [],
                "plan": None,
                "constraints": self._constraints(max_step, max_changes),
                "disclaimer": WHAT_IF_DISCLAIMER,
            }

        rows = []
        for f, new in candidates:
            row = dict(passenger)
            row[f] = float(new)
            rows.append(row)
        probs = self._prob_satisfied(rows)

        best_per_feature: dict[str, dict[str, Any]] = {}
        for (f, new), p in zip(candidates, probs):
            gain = float(p) - base_p
            current = best_per_feature.get(f)
            # prefer the larger gain; on a tie prefer the smaller change
            if current is None or gain > current["probability_change"] + 1e-12:
                best_per_feature[f] = {
                    "feature": f,
                    "from": int(passenger[f]),
                    "to": new,
                    "simulated_probability": float(p),
                    "probability_change": gain,
                }
        singles = sorted(
            best_per_feature.values(),
            key=lambda r: r["probability_change"], reverse=True,
        )

        plan = self._greedy_plan(passenger, singles, max_changes, base_p)
        return {
            "base_probability": base_p,
            "single_changes": singles[:top_n],
            "plan": plan,
            "constraints": self._constraints(max_step, max_changes),
            "disclaimer": WHAT_IF_DISCLAIMER,
        }

    def _greedy_plan(self, passenger, singles, max_changes, base_p):
        pool = [s for s in singles if s["probability_change"] > 0][: max(6, max_changes)]
        if not pool:
            return None
        best_combo, best_p = None, base_p
        # exhaustive search over the small pool (<= 6 features) is cheap
        options = [[None, (s["feature"], s["to"])] for s in pool]
        combos, rows = [], []
        for choice in product(*options):
            chosen = [c for c in choice if c is not None]
            if not chosen or len(chosen) > max_changes:
                continue
            row = dict(passenger)
            for f, v in chosen:
                row[f] = float(v)
            combos.append(chosen)
            rows.append(row)
        probs = self._prob_satisfied(rows)
        for chosen, p in zip(combos, probs):
            if p > best_p + 1e-12 or (
                best_combo is not None and abs(p - best_p) <= 1e-12 and len(chosen) < len(best_combo)
            ):
                best_combo, best_p = chosen, float(p)
        if best_combo is None:
            return None
        return {
            "changes": [
                {"feature": f, "from": int(passenger[f]), "to": v} for f, v in best_combo
            ],
            "simulated_probability": best_p,
            "probability_change": best_p - base_p,
            "predicted_class": CLASS_LABELS[int(best_p >= 0.5)],
        }

    # ---------------------------- misc -------------------------------------
    def _summary(self, p_sat: float) -> dict[str, Any]:
        prediction = int(p_sat >= 0.5)
        return {
            "prediction": prediction,
            "satisfaction": CLASS_LABELS[prediction],
            "probability_satisfied": p_sat,
            "needs_review": max(p_sat, 1 - p_sat) < self.confidence_threshold,
        }

    @staticmethod
    def _constraints(max_step: int, max_changes: int) -> dict[str, Any]:
        return {
            "adjustable_features": SERVICE_FEATURES,
            "rating_range": [1, RATING_MAX],
            "max_step_per_rating": int(max_step),
            "max_changes_in_plan": int(max_changes),
            "skips_not_applicable_ratings": True,
        }

    def info(self) -> dict[str, Any]:
        return {
            "model": type(self.model).__name__,
            "n_features": len(self.feature_columns),
            "confidence_threshold": self.confidence_threshold,
            "service_features": SERVICE_FEATURES,
            "metadata": self.metadata,
        }
