def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.get_json()["status"] == "ok"


def test_predict_endpoint(client, passenger):
    r = client.post("/predict", json=passenger)
    body = r.get_json()
    assert r.status_code == 200
    assert body["satisfaction"] in ("Satisfied", "Neutral or dissatisfied")
    assert "needs_review" in body["confidence"]


def test_analyze_endpoint_returns_all_novelty_parts(client, passenger):
    body = client.post("/analyze", json={"passenger": passenger}).get_json()
    assert {"prediction", "confidence", "explanation", "recommendations"} <= body.keys()


def test_whatif_endpoint(client, passenger):
    r = client.post("/whatif", json={"passenger": passenger, "changes": {"Seat comfort": 5}})
    assert r.status_code == 200
    assert "probability_change" in r.get_json()


def test_bad_request_returns_400(client, passenger):
    assert client.post("/predict", data="nope", content_type="text/plain").status_code == 400
    passenger["Class"] = "First"
    r = client.post("/predict", json=passenger)
    assert r.status_code == 400 and "Class" in r.get_json()["error"]
