
import pandas as pd

df = pd.read_csv("data/Full Data Set.csv")

print("=" * 60)
print("DATE INVESTIGATION")
print("=" * 60)

# 1. Count records by the year written in the CSV
years = df["Date"].astype(str).str[:4]
print("\n1. RECORDS BY RAW YEAR")
print(years.value_counts().sort_index())

# 2. Show unusual years
print("\n2. RECORDS FROM 1930, 1931, AND 2029")
unusual = df[years.isin(["1930", "1931", "2029"])]
print(unusual[["Date", "Time", "Temperature Front",
               "Humidity Front", "Temperature Middle"]].head(20))

# 3. Show the last records from those years
print("\n3. LAST 10 UNUSUAL-YEAR RECORDS")
print(unusual[["Date", "Time"]].tail(10))

# 4. Check the actual date strings
print("\n4. SAMPLE RAW DATE VALUES")
print(df["Date"].drop_duplicates().head(20).to_list())

print("\n5. TOTAL UNIQUE DATE VALUES")
print(df["Date"].nunique())

print("\nDATE INVESTIGATION COMPLETE!")
