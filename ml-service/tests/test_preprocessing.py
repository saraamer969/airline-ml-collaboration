import pytest

from airline_ml.preprocessing import (
    InputValidationError, encode_passengers, raw_feature_of, validate_passenger,
)


def test_single_row_categoricals_are_encoded(small_model, passenger):
    """Regression test: one-row get_dummies(drop_first) lost every category."""
    male = dict(passenger, Gender="Male", Class="Eco")
    X = encode_passengers([validate_passenger(male)], small_model.feature_columns,
                          small_model.arrival_delay_median)
    assert X.loc[0, "Gender_Male"] == 1
    assert X.loc[0, "Class_Eco"] == 1
    assert X.loc[0, "Class_Eco Plus"] == 0
    assert list(X.columns) == small_model.feature_columns


def test_missing_arrival_delay_is_imputed(small_model, passenger):
    passenger.pop("Arrival Delay in Minutes")
    X = encode_passengers([validate_passenger(passenger)], small_model.feature_columns,
                          small_model.arrival_delay_median)
    assert X.loc[0, "Arrival Delay in Minutes"] == small_model.arrival_delay_median


@pytest.mark.parametrize("field,value", [
    ("Gender", "Other"), ("Seat comfort", 7), ("Seat comfort", 2.5),
    ("Age", "abc"), ("Flight Distance", -1),
])
def test_invalid_input_rejected(passenger, field, value):
    passenger[field] = value
    with pytest.raises(InputValidationError):
        validate_passenger(passenger)


def test_missing_field_rejected(passenger):
    passenger.pop("Seat comfort")
    with pytest.raises(InputValidationError, match="Seat comfort"):
        validate_passenger(passenger)


def test_raw_feature_mapping():
    assert raw_feature_of("Class_Eco Plus") == "Class"
    assert raw_feature_of("Seat comfort") == "Seat comfort"
