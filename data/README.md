# Local data archive

`raw/` keeps the original files from the first weeks of the project exactly as they were: early notebook versions,
the first scraping notebooks, sample tender notice PDFs, the master backup CSV, the original train/test split and
the first diagrams. It is **kept on this computer only** (`data/raw/` is in `.gitignore`), because the files are
large, partly duplicated in `research/`, or not meant for publication.

The data the application uses lives elsewhere:

* `backend/data/tender_list_bangladesh.csv` — canonical tender dataset (11,117 rows)
* `backend/data/awards/egp_awards_clean_5000.csv` — e-GP contract awards (5,000 rows)
* `research/datasets/` — intermediate and audit datasets from the notebooks
