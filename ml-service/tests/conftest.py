import sys
from pathlib import Path

import pytest
from sklearn.ensemble import RandomForestClassifier

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from airline_ml.novelty import SatisfactionModel  # noqa: E402
from airline_ml.preprocessing import encode_training_frame, load_dataset  # noqa: E402

DATA = ROOT.parent / "dataset" / "train.csv"


@pytest.fixture(scope="session")
def small_model() -> SatisfactionModel:
    """A small forest trained on a dataset sample keeps the tests fast."""
    df = load_dataset(DATA).sample(n=4000, random_state=0)
    X, y, median = encode_training_frame(df)
    rf = RandomForestClassifier(n_estimators=25, max_depth=12, random_state=0, n_jobs=-1)
    rf.fit(X, y)
    return SatisfactionModel(rf, list(X.columns), median, confidence_threshold=0.8)


@pytest.fixture
def passenger() -> dict:
    return {
        "Gender": "Female", "Customer Type": "Loyal Customer", "Age": 35,
        "Type of Travel": "Business travel", "Class": "Business", "Flight Distance": 1200,
        "Inflight wifi service": 2, "Departure/Arrival time convenient": 3,
        "Ease of Online booking": 2, "Gate location": 3, "Food and drink": 3,
        "Online boarding": 2, "Seat comfort": 3, "Inflight entertainment": 3,
        "On-board service": 3, "Leg room service": 3, "Baggage handling": 4,
        "Checkin service": 3, "Inflight service": 4, "Cleanliness": 3,
        "Departure Delay in Minutes": 10, "Arrival Delay in Minutes": 15,
    }


@pytest.fixture
def client(small_model):
    from app import create_app

    app = create_app(small_model)
    app.testing = True
    return app.test_client()
