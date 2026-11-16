
from pathlib import Path

import pandas as pd

from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from sklearn.model_selection import (
    StratifiedKFold,
    RandomizedSearchCV
)
from sklearn.metrics import (
    make_scorer,
    roc_auc_score
)

ROOT = Path(__file__).resolve().parents[2]

SPLIT_DIR = ROOT / "ml" / "data" / "splits"
OUTPUT_DIR = ROOT / "ml" / "evaluation"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

X_train = pd.read_csv(SPLIT_DIR / "X_train.csv")
y_train = pd.read_csv(SPLIT_DIR / "y_train.csv").squeeze()

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42
)

models = {
    "Logistic Regression": (
        Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("model", LogisticRegression(
                max_iter=3000,
                random_state=42
            ))
        ]),
        {
            "model__C": [0.01, 0.1, 0.5, 1, 2, 5, 10, 20],
            "model__class_weight": [None, "balanced"],
            "model__solver": ["lbfgs"]
        }
    ),

    "SVM": (
        Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("model", SVC(
                kernel="rbf",
                probability=True,
                random_state=42
            ))
        ]),
        {
            "model__C": [0.1, 0.5, 1, 2, 5, 10],
            "model__gamma": ["scale", "auto", 0.01, 0.1],
            "model__class_weight": [None, "balanced"]
        }
    ),

    "Random Forest": (
        Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("model", RandomForestClassifier(
                random_state=42,
                n_jobs=-1
            ))
        ]),
        {
            "model__n_estimators": [200, 400, 600],
            "model__max_depth": [None, 5, 8, 12, 16],
            "model__min_samples_split": [2, 5, 10],
            "model__min_samples_leaf": [1, 2, 4],
            "model__max_features": ["sqrt", "log2"],
            "model__class_weight": [None, "balanced"]
        }
    )
}

results = []

for name, (pipeline, parameters) in models.items():

    print("\n" + "=" * 60)
    print(f"TUNING: {name}")
    print("=" * 60)

    search = RandomizedSearchCV(
        estimator=pipeline,
        param_distributions=parameters,
        n_iter=20,
        scoring="roc_auc",
        cv=cv,
        random_state=42,
        n_jobs=-1,
        refit=True,
        verbose=1
    )

    search.fit(X_train, y_train)

    print("\nBest ROC-AUC:", round(search.best_score_, 4))
    print("Best parameters:")
    print(search.best_params_)

    results.append({
        "model": name,
        "best_cv_roc_auc": search.best_score_,
        "best_parameters": str(search.best_params_)
    })

    output_path = (
        ROOT / "ml" / "artifacts" /
        f"tuned_{name.lower().replace(' ', '_')}.joblib"
    )

    import joblib
    joblib.dump(search.best_estimator_, output_path)

    print("Saved:", output_path)

results_df = pd.DataFrame(results)

results_df = results_df.sort_values(
    by="best_cv_roc_auc",
    ascending=False
)

results_df.to_csv(
    OUTPUT_DIR / "tuning_results.csv",
    index=False
)

print("\n" + "=" * 60)
print("HYPERPARAMETER TUNING SUMMARY")
print("=" * 60)

print(results_df.to_string(index=False))

print("\nTuning completed successfully.")
