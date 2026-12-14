import os
import re

import pandas as pd

# The base Google Sheets URL and the GID for each daily table
BASE_SHEET_URL = "https://docs.google.com/spreadsheets/d/e/2PACX-1vTcSGhi9RESl7CMCl1TQnrKe07Gx5Q696YiSB9jneIHqIP9lifpqSErgI3D5k9KtQXSdW5JpycIIr5e/pub"

SOURCES = [
    {"name": "Major", "gid": "1238978530", "output_dir": "daily_reservoir_data"},
    {"name": "Medium", "gid": "562386515", "output_dir": "medium_daily_reservoir_data"},
]


def fetch_sheet(gid):
    csv_url = f"{BASE_SHEET_URL}?gid={gid}&single=true&output=csv"
    # Read raw so title rows above the real header can be detected and skipped
    return pd.read_csv(csv_url, header=None, dtype=str, keep_default_na=False)


def find_header_row(raw):
    for i in range(min(12, len(raw))):
        cells = [str(value).strip().upper() for value in raw.iloc[i]]
        if cells and cells[0] == "NO" and any("RESERVOIR" in cell for cell in cells):
            return i
    return 0


def sheet_anchor(raw, header_row):
    # Medium tables date rows as "12-Dec" with no year; the title block carries it
    text = " ".join(str(value) for value in raw.iloc[:header_row].values.ravel())
    match = re.search(r"\b\d{1,2}-[A-Za-z]+-\d{4}\b", text)
    if match:
        return pd.to_datetime(match.group(0), dayfirst=True, errors="coerce")
    return pd.Timestamp.today().normalize()


def parse_date(value, anchor):
    text = str(value).strip()
    if not text:
        return pd.NaT
    if re.fullmatch(r"\d{1,2}-[A-Za-z]{3,}", text):
        return pd.to_datetime(
            f"{text}-{anchor.year}", format="%d-%b-%Y", errors="coerce"
        )
    if re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", text):
        # The sheet mixes D/M/Y and M/D/Y; pick the reading closest to the sheet date
        day_first = pd.to_datetime(text, format="%d/%m/%Y", errors="coerce")
        month_first = pd.to_datetime(text, format="%m/%d/%Y", errors="coerce")
        if pd.isna(day_first):
            return month_first
        if pd.isna(month_first):
            return day_first
        if abs((day_first - anchor).days) <= abs((month_first - anchor).days):
            return day_first
        return month_first
    return pd.to_datetime(text, errors="coerce")


def is_legacy_column(name):
    # Headers written by earlier runs for blank sheet columns
    text = str(name)
    return text.startswith("Unnamed:") or text.upper().startswith("EXTRA")


def normalize(raw, header_row, anchor):
    df = raw.iloc[header_row + 1:].copy()

    # The medium sheet repeats headers and leaves some blank; pandas 3.x needs unique labels
    columns = []
    seen = {}
    for index, value in enumerate(raw.iloc[header_row]):
        name = str(value).strip() or f"COL_{index + 1}"
        if name in seen:
            seen[name] += 1
            name = f"{name}_{seen[name] + 1}"
        else:
            seen[name] = 0
        columns.append(name)
    df.columns = columns

    # Drop the notes and district-summary blocks that follow the tank rows
    blank = df.apply(lambda row: all(str(value).strip() == "" for value in row), axis=1)
    if blank.any():
        df = df.loc[: blank.idxmax() - 1]

    res_col = next((column for column in df.columns if "reservoir" in column.lower()), None)
    date_col = next(
        (
            column
            for column in df.columns
            if column.upper() in ("DATE", "UPDATE DATE", "UPDATED DATE")
        ),
        None,
    )

    if res_col is None or date_col is None:
        raise ValueError(f"Could not find reservoir/date columns in {df.columns.tolist()}")

    df = df.rename(columns={res_col: "RESERVOIR", date_col: "UPDATED_DATE"})
    df["RESERVOIR"] = df["RESERVOIR"].astype(str).str.strip()
    df["UPDATED_DATE"] = df["UPDATED_DATE"].map(
        lambda value: parse_date(value, anchor)
    )

    # Keep day-month rows on the right side of a year boundary
    too_early = df["UPDATED_DATE"] < anchor - pd.Timedelta(days=180)
    too_late = df["UPDATED_DATE"] > anchor + pd.Timedelta(days=180)
    df.loc[too_early, "UPDATED_DATE"] += pd.DateOffset(years=1)
    df.loc[too_late, "UPDATED_DATE"] -= pd.DateOffset(years=1)

    return df[df["RESERVOIR"] != ""]


def update_source(source):
    print(f"Fetching '{source['name']}' daily data (gid {source['gid']})...")
    raw = fetch_sheet(source["gid"])
    header_row = find_header_row(raw)
    anchor = sheet_anchor(raw, header_row)
    daily_df = normalize(raw, header_row, anchor)

    output_dir = source["output_dir"]
    os.makedirs(output_dir, exist_ok=True)

    created = 0
    updated = 0

    for reservoir in daily_df["RESERVOIR"].dropna().unique():
        safe_res = "".join(
            char for char in str(reservoir) if char.isalnum() or char == " "
        ).strip().replace(" ", "_")
        filepath = os.path.join(output_dir, f"{safe_res}_daily.csv")
        res_df = daily_df[daily_df["RESERVOIR"] == reservoir].copy()

        if os.path.exists(filepath):
            existing_df = pd.read_csv(filepath)
            legacy = [
                column
                for column in existing_df.columns
                if is_legacy_column(column)
            ]
            if legacy:
                existing_df = existing_df.drop(columns=legacy)
            if "UPDATED_DATE" in existing_df.columns:
                existing_df["UPDATED_DATE"] = pd.to_datetime(
                    existing_df["UPDATED_DATE"], errors="coerce"
                )

            combined_df = pd.concat([existing_df, res_df], ignore_index=True)
            combined_df = combined_df.drop_duplicates(
                subset=["UPDATED_DATE"], keep="last"
            )
            combined_df = combined_df.sort_values(by="UPDATED_DATE")
            combined_df.to_csv(filepath, index=False)
            updated += 1
        else:
            res_df = res_df.sort_values(by="UPDATED_DATE")
            res_df.to_csv(filepath, index=False)
            created += 1

    print(
        f"  {source['name']}: {len(daily_df)} rows, "
        f"{created} created, {updated} updated"
    )


def main():
    print("=====================================================")
    print(" 📥 DOWNLOADING DAILY UPDATES")
    print("=====================================================\n")

    for source in SOURCES:
        try:
            update_source(source)
        except Exception as error:
            print(f"❌ Failed to update {source['name']} data: {error}")
            raise SystemExit(1)

    print("\n 🎉 UPDATE COMPLETE")
    print("=====================================================")


if __name__ == "__main__":
    main()
