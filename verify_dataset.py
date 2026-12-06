
import pandas as pd

# Load the main dataset
df = pd.read_csv("data/Full Data Set.csv")

print("=" * 60)
print("FULL DATASET VERIFICATION")
print("=" * 60)

# 1. Inspect original dates
print("\n1. FIRST 10 DATES")
print(df["Date"].head(10).to_string(index=False))

print("\n2. LAST 10 DATES")
print(df["Date"].tail(10).to_string(index=False))

# 2. Count dates by year
print("\n3. RECORDS PER YEAR")
dates = pd.to_datetime(df["Date"], errors="coerce")

print(dates.dt.year.value_counts().sort_index())

# 3. Examine zero measurements
print("\n4. ZERO MEASUREMENT EXAMPLES")

columns = [
    "Temperature Front",
    "Humidity Front",
    "Temperature Middle",
    "Humidity Middle",
    "Temperature Back",
    "Humidity Back"
]

for column in columns:
    print(f"\n{column}")

    zero_rows = df[df[column] == 0]

    print("Zero count:", len(zero_rows))

    if not zero_rows.empty:
        print(
            zero_rows[
                ["Date", "Time", column]
            ].head(5).to_string(index=False)
        )

# 4. Inspect testing dataset duplicates
test = pd.read_csv("data/Test Set.csv")

print("\n5. TEST DATASET DUPLICATE TIMESTAMPS")

timestamps = (
    test["Date"].astype(str)
    + " "
    + test["Time"].astype(str)
)

duplicates = test[timestamps.duplicated(keep=False)]

print(duplicates.to_string(index=False))

# 5. Inspect missing empirical predictions
print("\n6. MISSING EMPIRICAL PREDICTIONS")

missing = test[
    test["Empirical Simulated Temperature (Output)"].isna()
]

print(missing.to_string(index=False))

print("\nVERIFICATION COMPLETE!")
