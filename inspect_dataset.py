
import pandas as pd
import os

# Dataset folder
DATA_FOLDER = "data"

# CSV files
files = [
    "Full Data Set.csv",
    "Training Set.csv",
    "Test Set.csv"
]

for filename in files:
    filepath = os.path.join(DATA_FOLDER, filename)

    print("\n" + "=" * 60)
    print(f"DATASET: {filename}")
    print("=" * 60)

    try:
        # Load CSV
        df = pd.read_csv(filepath)

        # Basic information
        print("\n1. DATASET SIZE")
        print(f"Rows: {df.shape[0]}")
        print(f"Columns: {df.shape[1]}")

        # Column names
        print("\n2. COLUMN NAMES")
        print(df.columns.tolist())

        # Data types
        print("\n3. DATA TYPES")
        print(df.dtypes)

        # Missing values
        print("\n4. MISSING VALUES")
        print(df.isnull().sum())

        # Statistical summary
        print("\n5. STATISTICAL SUMMARY")
        print(df.describe(include="all").to_string())

        # First five rows
        print("\n6. FIRST FIVE ROWS")
        print(df.head().to_string(index=False))

    except Exception as error:
        print(f"ERROR: {error}")

print("\nDATASET INSPECTION COMPLETE!")
