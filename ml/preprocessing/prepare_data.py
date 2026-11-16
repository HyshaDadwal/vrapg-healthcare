
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = PROJECT_ROOT / "ml/data/diabetes.csv"
OUTPUT_DIR = PROJECT_ROOT / "ml/data/splits"

FEATURES = [
    "Pregnancies",
    "Glucose",
    "BloodPressure",
    "SkinThickness",
    "Insulin",
    "BMI",
    "DiabetesPedigreeFunction",
    "Age",
]

TARGET = "Outcome"

ZERO_AS_MISSING = [
    "Glucose",
    "BloodPressure",
    "SkinThickness",
    "Insulin",
    "BMI",
]

RANDOM_STATE = 42
TEST_SIZE = 0.20


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(DATA_PATH)

    required_columns = FEATURES + [TARGET]

    if list(df.columns) != required_columns:
        raise ValueError(
            f"Unexpected columns. Expected: {required_columns}"
        )

    if df.isnull().any().any():
        raise ValueError("Original dataset contains unexpected missing values.")

    if not df[TARGET].isin([0, 1]).all():
        raise ValueError("Target must contain only 0 and 1.")

    X = df[FEATURES].copy()
    y = df[TARGET].copy()

    # Convert impossible zero measurements to missing values.
    # Actual imputation will happen inside model pipelines.
    for column in ZERO_AS_MISSING:
        X[column] = X[column].replace(0, float("nan"))

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=y,
    )

    # Save the untouched feature values after zero-to-NaN conversion.
    X_train.to_csv(OUTPUT_DIR / "X_train.csv", index=False)
    X_test.to_csv(OUTPUT_DIR / "X_test.csv", index=False)

    y_train.to_frame(TARGET).to_csv(
        OUTPUT_DIR / "y_train.csv", index=False
    )
    y_test.to_frame(TARGET).to_csv(
        OUTPUT_DIR / "y_test.csv", index=False
    )

    print("DATA PREPARATION COMPLETED")
    print("-" * 45)

    print("Total records:", len(df))
    print("Training records:", len(X_train))
    print("Testing records:", len(X_test))

    print("\nTraining target distribution:")
    print(y_train.value_counts().sort_index())

    print("\nTesting target distribution:")
    print(y_test.value_counts().sort_index())

    print("\nMissing values introduced by zero handling:")
    print(X_train[ZERO_AS_MISSING].isnull().sum())

    print("\nSaved files:")
    for filename in [
        "X_train.csv",
        "X_test.csv",
        "y_train.csv",
        "y_test.csv",
    ]:
        print(OUTPUT_DIR / filename)


if __name__ == "__main__":
    main()
