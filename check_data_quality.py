
import pandas as pd
import os

DATA_FOLDER = "data"

files = [
    "Full Data Set.csv",
    "Training Set.csv",
    "Test Set.csv"
]

for filename in files:

    filepath = os.path.join(DATA_FOLDER, filename)
    df = pd.read_csv(filepath)

    print("\n" + "=" * 65)
    print("DATA QUALITY CHECK:", filename)
    print("=" * 65)

    # 1. Date range
    dates = pd.to_datetime(
        df["Date"].astype(str) + " " + df["Time"].astype(str),
        errors="coerce"
    )

    print("\n1. DATE RANGE")
    print("Earliest:", dates.min())
    print("Latest:", dates.max())
    print("Invalid dates:", dates.isna().sum())

    # 2. Duplicate records
    print("\n2. DUPLICATE RECORDS")
    print("Duplicate rows:", df.duplicated().sum())
    print("Duplicate timestamps:", dates.duplicated().sum())

    # 3. Zero values in numerical columns
    print("\n3. ZERO VALUES")

    numeric_columns = df.select_dtypes(
        include="number"
    ).columns

    for column in numeric_columns:
        print(f"{column}: {(df[column] == 0).sum()}")

    # 4. Missing values
    print("\n4. MISSING VALUES")
    print(df.isnull().sum())

    # 5. Category distribution
    print("\n5. CATEGORY DISTRIBUTION")

    for column in df.select_dtypes(
        include="object"
    ).columns:

        if column not in ["Date", "Time"]:
            print(f"\n{column}")
            print(df[column].value_counts().to_string())

print("\nDATA QUALITY CHECK COMPLETE!")
