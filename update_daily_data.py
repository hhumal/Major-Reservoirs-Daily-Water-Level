import os
import pandas as pd

# The base Google Sheets URL and the specific GID for the daily updates
BASE_SHEET_URL = "https://docs.google.com/spreadsheets/d/e/2PACX-1vTcSGhi9RESl7CMCl1TQnrKe07Gx5Q696YiSB9jneIHqIP9lifpqSErgI3D5k9KtQXSdW5JpycIIr5e/pub"
MAJOR_UPDATE_GID = "1238978530"

# Directory to store the individual reservoir daily files
OUTPUT_DIR = "daily_reservoir_data"
if not os.path.exists(OUTPUT_DIR):
    os.makedirs(OUTPUT_DIR)
    print(f"📁 Created directory: '{OUTPUT_DIR}'")

print("=====================================================")
print(" 📥 DOWNLOADING DAILY UPDATES")
print("=====================================================\n")

csv_url = f"{BASE_SHEET_URL}?gid={MAJOR_UPDATE_GID}&single=true&output=csv"

try:
    print("Fetching 'Major Reservoir' daily data...")
    daily_df = pd.read_csv(csv_url)
except Exception as e:
    print(f"❌ Failed to download data: {e}")
    exit(1) # Exit with an error code so GitHub Actions knows it failed

# Standardize Reservoir and Date columns
res_col = next((c for c in daily_df.columns if 'reservoir' in c.lower() or 'res_name' in c.lower()), None)
date_col = next((c for c in daily_df.columns if 'updated date' in c.lower() or 'date' in c.lower() or 'time' in c.lower()), None)

if res_col and res_col != 'RESERVOIR':
    daily_df = daily_df.rename(columns={res_col: 'RESERVOIR'})
if date_col and date_col != 'UPDATED_DATE':
    daily_df = daily_df.rename(columns={date_col: 'UPDATED_DATE'})

# Convert to proper datetime format
if 'UPDATED_DATE' in daily_df.columns:
    daily_df['UPDATED_DATE'] = pd.to_datetime(daily_df['UPDATED_DATE'], errors='coerce')

print("\n=====================================================")
print(" 🔄 APPENDING DATA TO SEPARATE CSVs")
print("=====================================================\n")

unique_reservoirs = daily_df['RESERVOIR'].dropna().unique()

total_created = 0
total_updated = 0

for res in unique_reservoirs:
    # Clean reservoir name for a safe, valid filename
    safe_res = "".join([c for c in str(res) if c.isalnum() or c == ' ']).strip().replace(" ", "_")
    filepath = os.path.join(OUTPUT_DIR, f"{safe_res}_daily.csv")
    
    # Isolate data for just this specific reservoir
    res_df = daily_df[daily_df['RESERVOIR'] == res].copy()
    
    if os.path.exists(filepath):
        # File exists: Load it, append new data, and deduplicate
        existing_df = pd.read_csv(filepath)
        if 'UPDATED_DATE' in existing_df.columns:
            existing_df['UPDATED_DATE'] = pd.to_datetime(existing_df['UPDATED_DATE'], errors='coerce')
            
        combined_df = pd.concat([existing_df, res_df], ignore_index=True)
        
        # Drop duplicate days (keeping the latest pulled version) and sort
        if 'UPDATED_DATE' in combined_df.columns:
            combined_df = combined_df.drop_duplicates(subset=['UPDATED_DATE'], keep='last')
            combined_df = combined_df.sort_values(by='UPDATED_DATE')
        else:
            combined_df = combined_df.drop_duplicates()
            
        combined_df.to_csv(filepath, index=False)
        total_updated += 1
    else:
        # File doesn't exist yet: Create it
        if 'UPDATED_DATE' in res_df.columns:
            res_df = res_df.sort_values(by='UPDATED_DATE')
        res_df.to_csv(filepath, index=False)
        total_created += 1

print(" 🎉 UPDATE COMPLETE")
print("=====================================================")
print(f"Files newly created: {total_created}")
print(f"Files appended/updated with new data: {total_updated}")
