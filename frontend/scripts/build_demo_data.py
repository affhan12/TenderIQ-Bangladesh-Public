"""Build the demo tender sample used by the frontend in demo mode.

Reads the existing e-GP dataset (read-only) and writes a small JSON sample to
src/mocks/data/tenders.sample.json. The original dataset is never modified.

Usage:
    python scripts/build_demo_data.py /path/to/tender_list_bangladesh.csv
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("tender_list_bangladesh.csv")
OUT = Path(__file__).resolve().parents[1] / "src" / "mocks" / "data" / "tenders.sample.json"
PRIORITY = ("IT Services", "Software")


def parse_date(value: str):
    value = (value or "").strip().rstrip(",").strip()
    try:
        return datetime.strptime(value, "%d-%b-%Y %H:%M")
    except ValueError:
        return None


df = pd.read_csv(SRC, dtype=str).fillna("")
df = df.drop_duplicates(subset="tender_id", keep="first")
df["domain"] = df["category"].str.split(" - ").str[0].str.strip()
df["tender_type"] = df["category"].str.split(" - ").str[1].fillna("").str.strip()
df["published"] = df["publication_date"].map(parse_date)
df["closing"] = df["closing_date"].map(parse_date)
df = df[df["published"].notna() & df["closing"].notna()]
df = df.sort_values("published", ascending=False)

priority = pd.concat([
    df[df["domain"] == "Software"].head(160),
    df[df["domain"] == "IT Services"].head(60),
])
others = (
    df[~df["domain"].isin(PRIORITY)]
    .groupby("domain", group_keys=False)
    .head(30)
)
sample = pd.concat([priority, others]).sort_values("published", ascending=False)

rows = []
for _, r in sample.iterrows():
    method = " ".join(r["procurement_method"].replace(",", " ").split())
    rows.append({
        "egpTenderId": r["tender_id"],
        "title": " ".join(r["tender_title"].split()),
        "organization": " ".join(r["organization"].split()),
        "portalCategory": r["category"],
        "domain": r["domain"],
        "tenderType": r["tender_type"],
        "procurementMethod": method,
        "publishedAt": r["published"].strftime("%Y-%m-%dT%H:%M:00+06:00"),
        "closingAt": r["closing"].strftime("%Y-%m-%dT%H:%M:00+06:00"),
    })

OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=0))
print(f"Wrote {len(rows)} tenders to {OUT}")
