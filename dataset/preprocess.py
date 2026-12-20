"""Reproduce the preprocessing and data splits used by the research model.

Writes dataset/processed/{train,validation,test}.csv (git-ignored) and prints
a short summary. Shares code with the ML service so there is one source of truth.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ml-service"))

from airline_ml.preprocessing import encode_training_frame, load_dataset  # noqa: E402
from airline_ml.train import split_data  # noqa: E402


def main() -> None:
    raw = load_dataset(HERE / "train.csv")
    print(f"raw shape: {raw.shape}")
    print("missing values:\n", raw.isna().sum()[raw.isna().sum() > 0].to_string())
    print("target distribution:\n", raw["satisfaction"].value_counts(normalize=True).round(4).to_string())

    X, y, median = encode_training_frame(raw)
    print(f"encoded features: {X.shape[1]} | arrival-delay median: {median}")
    _, _, X_train, y_train, X_val, y_val, X_test, y_test = split_data(X, y)

    out = HERE / "processed"
    out.mkdir(exist_ok=True)
    for name, Xs, ys in [("train", X_train, y_train), ("validation", X_val, y_val), ("test", X_test, y_test)]:
        Xs.assign(satisfaction=ys).to_csv(out / f"{name}.csv", index=False)
        print(f"{name:<10} {len(Xs):>6} rows  positive rate {ys.mean():.3f}")


if __name__ == "__main__":
    main()
