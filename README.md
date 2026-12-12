# Major & Medium Reservoirs — Daily Water Level & Storage

Automated archive of Sri Lanka Irrigation Department reservoir data, published as a Google Sheet.

## Data source

Published sheet: <https://docs.google.com/spreadsheets/d/e/2PACX-1vTcSGhi9RESl7CMCl1TQnrKe07Gx5Q696YiSB9jneIHqIP9lifpqSErgI3D5k9KtQXSdW5JpycIIr5e/pub>

| Type | GID |
| --- | --- |
| Major reservoirs | `1238978530` |
| Medium reservoirs | `562386515` |

The Medium table is the tab titled **DAILY WATER LEVEL & STORAGE OF MEDIUM RESERVOIRS**. Its `DATE` column has no year, so the script takes the year from the sheet's own title block.

## Layout

- `daily_reservoir_data/` — one CSV per major reservoir.
- `medium_daily_reservoir_data/` — one CSV per medium reservoir.
- `reservoir_historical_data/` — seasonal historical series (Maha/Yala) for major reservoirs.

Each run appends new dates, deduplicates on `UPDATED_DATE`, and sorts chronologically.

## Running

```bash
pip install -r requirements.txt
python update_daily_data.py
```

## VPS deployment

The archive runs on the VPS at `/home/ubuntu/major-reservoirs-daily-water-level`:

```bash
deploy/vps/run_update.sh
```

Logs go to `/home/ubuntu/major-reservoirs-daily-water-level-logs/update.log`. Data is saved locally on every run and pushed to GitHub at most once per day.
