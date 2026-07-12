"""
load_data.py
Loads and cleans raw Texas RRC lease production CSV data.

The RRC export has a few quirks we need to handle:
- Several metadata rows at the top (lease name, county, date range, etc.)
- Numbers are stored as quoted strings with thousands commas, e.g. "1,855"
- A "Total" row at the very bottom that isn't a real data row
- The Operator/Field columns are only filled in on the row where they change
"""

import pandas as pd


def load_rrc_production_csv(filepath: str) -> pd.DataFrame:
    df = pd.read_csv(
        filepath,
        skiprows=11,  # skip the metadata + header rows
        header=None,
        names=[
            "Date", "Oil_Production", "Oil_Disposition",
            "Gas_Production", "Gas_Disposition",
            "Operator", "Operator_No", "Field", "Field_No"
        ],
    )

    # Defensively drop any stray header/"Date"/"Total" rows in case the
    # export has a slightly different number of metadata lines next time
    df["Date"] = df["Date"].astype(str).str.strip()
    df = df[~df["Date"].isin(["Date", "Total", "nan"])].copy()

    # Parse the cleaned Date column to real dates
    df["Date"] = pd.to_datetime(df["Date"], format="%b %Y")

    # Convert the numeric columns from strings like "1,855" to floats
    numeric_cols = ["Oil_Production", "Oil_Disposition", "Gas_Production", "Gas_Disposition"]
    for col in numeric_cols:
        df[col] = (
            df[col]
            .astype(str)
            .str.replace(",", "", regex=False)
            .replace("nan", "0")
            .astype(float)
        )

    # Forward-fill Operator/Field since RRC only fills them in when they change
    df["Operator"] = df["Operator"].ffill()
    df["Field"] = df["Field"].ffill()

    df = df.sort_values("Date").reset_index(drop=True)

    # Add a "Month" column: 0, 1, 2, ... matching what you did in Excel
    df["Month"] = range(len(df))

    return df


if __name__ == "__main__":
    df = load_rrc_production_csv("data/chevron_23_midland_county.csv")
    print(df.shape)
    print(df.head())
    print(df.tail())
    print("\nTotal actual cumulative oil production (bbl):", df["Oil_Production"].sum())
