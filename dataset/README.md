# Dataset: Airline Passenger Satisfaction

| Item | Value |
|---|---|
| File | `train.csv` (12.2 MB, committed in full, below the 100 MB limit) |
| Source | Kaggle, "Airline Passenger Satisfaction" (T. Klein), derived from a US airline passenger survey |
| Rows | 103,904 passengers |
| Columns | 25 (index, id, 22 predictors, 1 target) |
| Target | `satisfaction`: `satisfied` (43.3%) vs `neutral or dissatisfied` (56.7%) |
| Missing values | `Arrival Delay in Minutes`: 310 rows, imputed with the training median |

## Data dictionary

| Column | Type | Values / range | Notes |
|---|---|---|---|
| `Unnamed: 0`, `id` | int | - | Row index and passenger id, **dropped** before modelling |
| `Gender` | categorical | Female, Male | one-hot (drop first) |
| `Customer Type` | categorical | Loyal Customer, disloyal Customer | one-hot |
| `Age` | int | 7-85 | years |
| `Type of Travel` | categorical | Business travel, Personal Travel | one-hot |
| `Class` | categorical | Business, Eco, Eco Plus | one-hot |
| `Flight Distance` | int | 31-4983 | miles |
| `Inflight wifi service` | rating | 0-5 | 0 = not applicable |
| `Departure/Arrival time convenient` | rating | 0-5 | |
| `Ease of Online booking` | rating | 0-5 | |
| `Gate location` | rating | 0-5 | |
| `Food and drink` | rating | 0-5 | |
| `Online boarding` | rating | 0-5 | |
| `Seat comfort` | rating | 0-5 | |
| `Inflight entertainment` | rating | 0-5 | |
| `On-board service` | rating | 0-5 | |
| `Leg room service` | rating | 0-5 | |
| `Baggage handling` | rating | 0-5 | |
| `Checkin service` | rating | 0-5 | |
| `Inflight service` | rating | 0-5 | |
| `Cleanliness` | rating | 0-5 | |
| `Departure Delay in Minutes` | int | 0-1592 | |
| `Arrival Delay in Minutes` | float | 0-1584 | 310 missing -> median |
| `satisfaction` | target | satisfied / neutral or dissatisfied | mapped to 1 / 0 |

The 14 rating columns are the **adjustable service features** used by the what-if simulator.

## Preprocessing

`preprocess.py` reproduces the exact pipeline used by the model
(`ml-service/airline_ml/preprocessing.py`):

1. drop `Unnamed: 0` and `id`;
2. impute missing `Arrival Delay in Minutes` with the median;
3. map the target to 0/1;
4. one-hot encode the 4 categorical columns with `drop_first=True` (23 model features);
5. stratified split: 20% test (random_state 42, identical to the semester baseline),
   then 80/20 train/validation of the remainder.

```bash
python dataset/preprocess.py            # prints a summary and writes dataset/processed/*.csv
```
