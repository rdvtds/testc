from pathlib import Path
import zipfile, re, json, sys
import numpy as np
import pandas as pd

ZIP = Path("alltest.zip")
if not ZIP.exists():
    raise FileNotFoundError("alltest.zip not found in repository checkout")
with zipfile.ZipFile(ZIP) as z:
    names = z.namelist()
    print("ZIP_MEMBERS", json.dumps([(n, z.getinfo(n).file_size) for n in names]))
    csvs = [n for n in names if n.lower().endswith(".csv")]
    wanted = next((n for n in csvs if Path(n).name.lower() == "alltrain.csv"), None)
    if wanted is None:
        wanted = next((n for n in csvs if Path(n).name.lower() == "alltest.csv"), None)
        print("FILENAME_MISMATCH: alltrain.csv absent; using archive member:", wanted)
    if wanted is None:
        print("ERROR: no supported training CSV found; CSV members:", csvs)
        sys.exit(2)
    z.extract(wanted, ".")
    csv_path = Path(wanted)

df = pd.read_csv(csv_path, low_memory=False)
print("SHAPE", df.shape)
print("COLUMNS", json.dumps(list(df.columns), ensure_ascii=False))
print("DTYPES", json.dumps({str(c): str(t) for c, t in df.dtypes.items()}, ensure_ascii=False))
print("MEMORY_MB", round(df.memory_usage(deep=True).sum()/1024**2, 2))

required = ["Open", "High", "Low", "Close", "Volume", "nOpen1", "nClose1"]
missing = [c for c in required if c not in df]
print("MISSING_REQUIRED", missing)
if not missing:
    op = pd.to_numeric(df["nOpen1"], errors="coerce")
    cl = pd.to_numeric(df["nClose1"], errors="coerce")
    gross = (cl-op)*50
    pnl = gross-6
    valid = gross.notna()
    y = (cl > op).astype("Int64")
    print("TARGET_COUNTS", json.dumps(y.value_counts(dropna=False).to_dict()))
    print("GROSS_RETURN_STATS", json.dumps(gross[valid].describe().to_dict(), default=str))
    print("NET_PNL_STATS", json.dumps(pnl[valid].describe().to_dict(), default=str))
    print("P_UP_NET", float((pnl[valid] > 0).mean()))
    for c in ["Date", "Datetime", "Timestamp", "Time"]:
        if c in df:
            s = df[c]
            parsed = pd.to_datetime(s, errors="coerce")
            if parsed.notna().sum():
                print("ORDER_AUDIT", c, "valid", int(parsed.notna().sum()),
                      "monotonic_increasing", bool(parsed.is_monotonic_increasing),
                      "monotonic_decreasing", bool(parsed.is_monotonic_decreasing),
                      "duplicates", int(parsed.duplicated().sum()))
                break

future_pat = re.compile(r"(?:^n(?:open|close|high|low)\\d+$|next|future|forward|target|label|pnl|outcome)", re.I)
time_pat = re.compile(r"(date|time|timestamp|hour|minute|second|weekday|dayofweek|month|year|session_id)", re.I)
print("FUTURE_NAME_CANDIDATES", [str(c) for c in df.columns if future_pat.search(str(c))])
print("TIME_NAME_CANDIDATES", [str(c) for c in df.columns if time_pat.search(str(c))])
print("DUPLICATE_COLUMNS", list(df.columns[df.columns.duplicated()]))
print("DUPLICATE_ROWS", int(df.duplicated().sum()))
print("HEAD", df.head(3).to_json(orient="records", date_format="iso"))
print("TAIL", df.tail(3).to_json(orient="records", date_format="iso"))
print("MISSINGNESS_TOP30", json.dumps(df.isna().mean().sort_values(ascending=False).head(30).to_dict(), default=str))

