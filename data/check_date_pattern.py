
import pandas as pd

df = pd.read_csv("data/Full Data Set.csv")

df["Date"] = pd.to_datetime(
    df["Date"], format="%Y/%m/%d"
)

df["Year"] = df["Date"].dt.year
df["Month"] = df["Date"].dt.month
df["Day"] = df["Date"].dt.day

print("YEAR DISTRIBUTION")
print(df["Year"].value_counts().sort_index())

print("\nMONTH DISTRIBUTION")
print(df["Month"].value_counts().sort_index())

print("\nDAY DISTRIBUTION")
print(df["Day"].value_counts().sort_index())

print("\nRECORDS FROM UNUSUAL YEARS")
print(df[df["Year"].isin([1930, 1931, 2029])][
    ["Date", "Temperature Front", "Humidity Front"]
].groupby("Date").size())
