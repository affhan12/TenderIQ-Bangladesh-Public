# Daily e-GP scraper

Collects **new** tender notices from the public e-GP tender search every day and stores them in MySQL.
There is no backfill of older tenders: the first run collects the last 24 hours, every later run continues
from the newest tender of the previous successful run.

## What one run does

1. Reads the public search (`POST /TenderDetailsServlet`, `funName=AllTenders`, no keyword), newest first,
   50 tenders per page, with 3 seconds between requests.
2. Stops when a whole page is older than the cutoff (newest tender of the last successful run minus 12 hours),
   when the list ends, or after 100 pages.
3. Saves everything it read to `backend/storage/private/scrapes/egp_<date>_<time>.csv` (not in Git).
4. New tenders are inserted with:
   * the e-GP status (`Live`, `Being processed`, `Re-Tendered`, `Contract Awarded`, …),
   * a provenance record (the listing row exactly as shown, as JSON),
   * **keyword-rule labels** (source `rule`): the project's 295 search keywords (+9 additions, see below)
     (`backend/app/domain/domain_keywords.json`, copied from the research notebook, plus documented additions) matched as whole words in the
     title. Tenders that match no keyword stay **unclassified** — stored, searchable, but in no domain,
   * model suggestions (source `model`), as for CSV imports.
5. Tenders already in the database are never overwritten. Only their e-GP status is updated, and a changed
   listing row is added as another provenance record.
6. The run is recorded in the `scrape_runs` table, also when it fails.

Label precedence for filtering and matching: admin correction → collection label (`portal`, original dataset) →
keyword-rule label (`rule`). Model suggestions never count.

**Keyword-rule labels are not the same as the original collection labels.** The original dataset was labelled by
the portal's own keyword search. Matching the same keywords locally in titles gives the same domains for 75.6% of
the 10,582 original tenders, at least one common domain for 87.6%, and no domain for 10.0%.

### Keyword additions

`domain_keywords.json` keeps the notebook's keywords unchanged under `domains` and later additions separately under
`additions`, with date and reason. On 2026-11-23 nine keywords were added after reading the unclassified titles of the
first run: Renovation, Earth Filling (Construction & Civil Works); Medicine (Pharmaceuticals & Medical Supplies);
Furniture, Stationery, Stationary (Office Equipment & Furniture); Vehicle, Tyre, Tire (Vehicles & Transportation).
Effect: unclassified tenders in that run 506 → 445 of 600; on the original 10,582 tenders, exact agreement with the
collection labels 75.6% → 72.5% and at least one common domain 87.6% → 87.8%. "Repair" alone was rejected because it
also matches vehicle and equipment repairs. After changing the keywords, run `python -m app.cli apply-keyword-rules`
(it only adds labels to scraped tenders; CSV-imported tenders are not touched).

## Commands

```bash
cd backend && source .venv/bin/activate
alembic upgrade head                                  # once: adds scrape_runs, tenders.portal_status, source "rule"
python -m app.cli scrape-egp --dry-run --max-pages 2  # read 2 pages, write a snapshot, change nothing
python -m app.cli scrape-egp                          # real run
python -m app.cli scrape-history                      # last runs
```

Settings (`backend/.env`, defaults in `.env.example`): `EGP_BASE_URL`, `EGP_REQUEST_DELAY_SECONDS`,
`EGP_PAGE_SIZE`, `EGP_MAX_PAGES`, `EGP_FIRST_RUN_HOURS`, `EGP_OVERLAP_HOURS`.

## Daily schedule on macOS (launchd)

The job runs at 02:00. If the Mac is asleep at that time, launchd starts it after the Mac wakes; if the Mac is
switched off, that day's run is skipped and the next run catches up through the cutoff. MySQL must be running.

```bash
BACKEND="$HOME/Desktop/TenderIQ_Bangladesh/backend"
sed "s|__BACKEND_DIR__|$BACKEND|g" "$BACKEND/deploy/macos/com.tenderiq.egp-scrape.plist" > ~/Library/LaunchAgents/com.tenderiq.egp-scrape.plist
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.tenderiq.egp-scrape.plist
launchctl kickstart -k gui/$(id -u)/com.tenderiq.egp-scrape   # run once now to test
tail -n 40 "$BACKEND/storage/private/logs/egp_scrape.log"
```

Stop the schedule: `launchctl bootout gui/$(id -u)/com.tenderiq.egp-scrape`.

If the log is empty and `/tmp/tenderiq-egp-scrape.err` says *Operation not permitted*, macOS is blocking access
to the Desktop folder for background jobs: allow it under System Settings → Privacy & Security → Files and Folders
(or Full Disk Access) for `/bin/zsh`.

## Troubleshooting

| Message | Cause | Fix |
|---|---|---|
| `nodename nor servname provided` | the Mac cannot resolve `www.eprocure.gov.bd` | keep `EGP_BASE_URL=https://eprocure.gov.bd` |
| `CERTIFICATE_VERIFY_FAILED` | python.org Python without CA certificates | run `/Applications/Python 3.12/Install Certificates.command` |
| `stop_reason: max_pages` | more new tenders than 100 pages (e.g. after a long pause) | run again with `--max-pages 300` |

Certificate checks are never switched off.

## Not done yet

* Monthly proposal of new domains from unclassified tenders, and monthly candidate model with approval.
* Re-checking the status of tenders that are no longer on the first pages.
