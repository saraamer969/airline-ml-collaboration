"""Shared preprocessing for training and inference.

The same encoding is used when the model is trained and when a single
passenger is scored, so the feature order and one-hot columns always match.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

import pandas as pd

TARGET = "satisfaction"
TARGET_MAP = {"neutral or dissatisfied": 0, "satisfied": 1}
CLASS_LABELS = {0: "Neutral or dissatisfied", 1: "Satisfied"}

# Categorical inputs and the values seen in the dataset.
CATEGORICAL_VALUES: dict[str, list[str]] = {
    "Gender": ["Female", "Male"],
    "Customer Type": ["Loyal Customer", "disloyal Customer"],
    "Type of Travel": ["Business travel", "Personal Travel"],
    "Class": ["Business", "Eco", "Eco Plus"],
}
CATEGORICAL_FEATURES = list(CATEGORICAL_VALUES)

# Service ratings (0 = not applicable / not rated, 1..5 = rating).
SERVICE_FEATURES = [
    "Inflight wifi service",
    "Departure/Arrival time convenient",
    "Ease of Online booking",
    "Gate location",
    "Food and drink",
    "Online boarding",
    "Seat comfort",
    "Inflight entertainment",
    "On-board service",
    "Leg room service",
    "Baggage handling",
    "Checkin service",
    "Inflight service",
    "Cleanliness",
]

NUMERIC_FEATURES = [
    "Age",
    "Flight Distance",
    *SERVICE_FEATURES,
    "Departure Delay in Minutes",
    "Arrival Delay in Minutes",
]

RAW_FEATURES = [
    "Gender",
    "Customer Type",
    "Age",
    "Type of Travel",
    "Class",
    "Flight Distance",
    *SERVICE_FEATURES,
    "Departure Delay in Minutes",
    "Arrival Delay in Minutes",
]

RATING_MIN, RATING_MAX = 0, 5


class InputValidationError(ValueError):
    """Raised when a passenger record cannot be scored."""


def load_dataset(path: str | Path) -> pd.DataFrame:
    """Load the Kaggle airline satisfaction CSV and drop index columns."""
    df = pd.read_csv(path)
    return df.drop(columns=["Unnamed: 0", "id"], errors="ignore")


def encode_training_frame(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, float]:
    """Clean and one-hot encode the full dataset exactly like the baseline.

    Returns the feature matrix, the binary target and the arrival-delay median
    used for imputation (needed again at inference time).
    """
    df = df.copy()
    median = float(df["Arrival Delay in Minutes"].median())
    df["Arrival Delay in Minutes"] = df["Arrival Delay in Minutes"].fillna(median)
    y = df[TARGET].map(TARGET_MAP).astype(int)
    X = pd.get_dummies(
        df.drop(columns=[TARGET]), columns=CATEGORICAL_FEATURES, drop_first=True
    )
    X = X.astype(float)
    return X, y, median


def validate_passenger(data: Any) -> dict[str, Any]:
    """Validate a raw passenger dict and return a cleaned copy.

    Missing arrival delay is allowed (imputed later); every other field is
    required so that the model never silently scores incomplete input.
    """
    if not isinstance(data, Mapping):
        raise InputValidationError("Passenger data must be a JSON object.")

    clean: dict[str, Any] = {}
    missing = [
        f for f in RAW_FEATURES
        if f not in data and f != "Arrival Delay in Minutes"
    ]
    if missing:
        raise InputValidationError(f"Missing fields: {', '.join(missing)}")

    for feature, allowed in CATEGORICAL_VALUES.items():
        value = data[feature]
        if value not in allowed:
            raise InputValidationError(
                f"'{feature}' must be one of {allowed}, got {value!r}."
            )
        clean[feature] = value

    for feature in NUMERIC_FEATURES:
        if feature not in data or data[feature] in (None, ""):
            if feature == "Arrival Delay in Minutes":
                clean[feature] = None
                continue
        try:
            value = float(data[feature])
        except (TypeError, ValueError) as exc:
            raise InputValidationError(f"'{feature}' must be a number.") from exc
        if value < 0:
            raise InputValidationError(f"'{feature}' cannot be negative.")
        if feature in SERVICE_FEATURES:
            if value != int(value) or not RATING_MIN <= value <= RATING_MAX:
                raise InputValidationError(
                    f"'{feature}' must be a whole rating from 0 to 5."
                )
        clean[feature] = value
    return clean


def encode_passengers(
    passengers: list[Mapping[str, Any]],
    feature_columns: list[str],
    arrival_delay_median: float,
) -> pd.DataFrame:
    """Encode already validated passengers into the trained feature layout.

    One-hot columns are set explicitly instead of calling ``get_dummies`` on a
    single row: with ``drop_first=True`` a one-row frame would drop the only
    category present and every categorical input would be read as the
    reference category (for example every passenger would look "Female").
    """
    rows = []
    for p in passengers:
        row = dict.fromkeys(feature_columns, 0.0)
        for feature in NUMERIC_FEATURES:
            value = p.get(feature)
            if value is None:
                value = arrival_delay_median
            row[feature] = float(value)
        for feature in CATEGORICAL_FEATURES:
            column = f"{feature}_{p[feature]}"
            if column in row:
                row[column] = 1.0
        rows.append(row)
    return pd.DataFrame(rows, columns=feature_columns).astype(float)


def raw_feature_of(column: str) -> str:
    """Map an encoded column (e.g. ``Class_Eco``) back to its raw feature."""
    for feature in CATEGORICAL_FEATURES:
        if column.startswith(f"{feature}_"):
            return feature
    return column
