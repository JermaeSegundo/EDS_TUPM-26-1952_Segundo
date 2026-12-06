
import pandas as pd

df = pd.read_csv("data/Full Data Set.csv")

print("ORIGINAL DATE VALUES")
print("====================")

print("First 10 dates:")
print(df["Date"].head(10).to_list())

print("\nLast 10 dates:")
print(df["Date"].tail(10).to_list())

print("\nUnique years:")
years = df["Date"].astype(str).str[:4].value_counts().sort_index()
print(years)

print("\nDate range:")
print("Minimum:", df["Date"].min())
print("Maximum:", df["Date"].max())

