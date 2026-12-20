import numpy as np
import pytest

from airline_ml.novelty import select_confidence_threshold, selective_metrics
from airline_ml.preprocessing import InputValidationError, SERVICE_FEATURES


def test_predict_has_confidence_flag(small_model, passenger):
    r = small_model.predict(passenger)
    p = r["probabilities"]
    assert abs(p["satisfied"] + p["neutral_or_dissatisfied"] - 1) < 1e-9
    assert r["confidence"]["score"] == pytest.approx(max(p.values()))
    assert r["confidence"]["needs_review"] == (r["confidence"]["score"] < 0.8)


def test_shap_explanation_is_additive(small_model, passenger):
    e = small_model.explain(passenger)
    prob = small_model.predict(passenger)["probabilities"]["satisfied"]
    assert e["predicted_value"] == pytest.approx(prob, abs=1e-6)
    names = {c["feature"] for c in e["all_contributions"]}
    assert "Class" in names and "Class_Eco" not in names  # grouped one-hot
    assert len(e["supporting"]) <= 6


def test_what_if_reports_before_and_after(small_model, passenger):
    r = small_model.what_if(passenger, {"Online boarding": 5, "Inflight wifi service": 5})
    assert r["probability_change"] == pytest.approx(
        r["simulated"]["probability_satisfied"] - r["original"]["probability_satisfied"])
    assert "not a proven causal effect" in r["disclaimer"]


@pytest.mark.parametrize("changes", [
    {"Age": 30}, {"Online boarding": 6}, {"Online boarding": 0}, {}, None,
])
def test_what_if_rejects_infeasible_changes(small_model, passenger, changes):
    with pytest.raises(InputValidationError):
        small_model.what_if(passenger, changes)


def test_recommendations_respect_constraints(small_model, passenger):
    passenger["Gate location"] = 0  # not applicable -> must not be changed
    r = small_model.recommend(passenger, max_step=2, top_n=20, max_changes=2)
    for s in r["single_changes"]:
        assert s["feature"] in SERVICE_FEATURES and s["feature"] != "Gate location"
        assert s["from"] < s["to"] <= min(5, s["from"] + 2)
    gains = [s["probability_change"] for s in r["single_changes"]]
    assert gains == sorted(gains, reverse=True)
    if r["plan"]:
        assert 1 <= len(r["plan"]["changes"]) <= 2
        assert r["plan"]["probability_change"] >= gains[0] - 1e-9


def test_all_ratings_maxed_gives_no_recommendation(small_model, passenger):
    for f in SERVICE_FEATURES:
        passenger[f] = 5
    r = small_model.recommend(passenger)
    assert r["single_changes"] == [] and r["plan"] is None


def test_threshold_selected_on_validation():
    rng = np.random.default_rng(0)
    conf = rng.uniform(0.5, 1.0, 5000)
    correct = rng.uniform(size=5000) < conf  # errors concentrate at low confidence
    chosen = select_confidence_threshold(conf, correct, target_error=0.05)
    m = selective_metrics(conf, correct, chosen["threshold"])
    assert m["unflagged_error"] <= 0.05
    lower = selective_metrics(conf, correct, chosen["threshold"] - 0.01)
    assert lower["unflagged_error"] > 0.05  # smallest threshold meeting target
    assert 0 < m["coverage"] < 1
