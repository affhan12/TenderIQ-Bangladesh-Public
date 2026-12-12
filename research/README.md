# Research: dataset and domain-classification model

Research code stays here; production code is in `../backend`. Nothing in this folder is imported by the backend.

## Notebooks

### `notebooks/TenderIQ_Bangladesh_Data_Processing.ipynb` — main data-processing notebook

The complete Colab pipeline (302 cells: collection → cleaning → EDA → feature engineering → domain model → release).
It is published **without cell outputs**; its code and markdown are identical to the latest saved Colab version of
14 Nov 2026. The four earlier saved versions and the full run with outputs are kept locally only (not in Git).
This is the notebook to open and edit in Colab — see [`../docs/colab_github_workflow.md`](../docs/colab_github_workflow.md).

### `notebooks/TenderIQ_Bangladesh_Data_Processing_Organized.ipynb` — organized reading copy (5 Dec 2026)

The same 302-cell pipeline arranged into 19 parts with a title, key results, a table of contents, a heading for
every step and `Part.Step` numbering (the original step number is kept beside each heading, e.g. Step 17.13 =
original STEP 67M, the released model). Code is unchanged apart from the renumbered `# STEP` comment lines; one
empty cell was removed. Published without outputs; the copy with outputs is kept locally in `master_versions/`.

### `notebooks/TenderIQ_eGP_Award_Intelligence.ipynb` — e-GP contract award intelligence (started 5 Dec 2026)

Collects the public e-GP eContracts (Awarded Contracts) list, links awards to TenderIQ tenders by Tender ID,
assigns domains (dataset labels or the released model), builds winner profiles and domain summaries, and provides
a similar-award lookup ("who won work like this, at what value"). Not run yet; Part 2 first discovers the request
the eContracts page uses. Outputs go to `TenderIQ-BD/data/awards/` on Google Drive.

### `notebooks/sequential/` — the master notebook split into 9 readable stages (unchanged)

01 Data Collection · 02 Dataset Integration · 03 EDA · 04 Cleaning & Preprocessing · 05 Feature Engineering ·
06 Domain Analysis & ML Preparation · 07 ML Classification & Evaluation · 08 Tender Document Evidence · 09 Metadata Intelligence.
Split from an earlier saved version of the main notebook; `notebook_manifest.csv` maps each to its source cells. Outputs are kept.

### `notebooks/data_collection/`

`web_data_Scraping_P1.ipynb` (4 Nov) and `Final_Scraping.ipynb` (8 Nov): the e-GP portal scraping notebooks.

## Datasets (`datasets/`)

| Path | What it is |
|---|---|
| `../backend/data/tender_list_bangladesh.csv` | **Final dataset** used by the platform: 11,117 rows, 10,583 tender IDs, 10 domains (not duplicated here) |
| `collected_per_category/` | Raw scraped e-GP results per category (provenance) |
| `processed_reports/` | Duplicate, conflict and quality reports from cleaning |
| `manual_review/` | Manual domain verification and tender-document evidence trackers |
| `data_audit/` | Schema, inventory and source-coverage audits (step 68) |
| *(local only)* `TenderIQ_Final_Master_Backup.csv` | Earlier master backup (2.4 MB); kept locally, not in Git |
| *(local only)* `sample_tender_documents/` | Seven sample e-GP tender PDFs used for document-evidence and upload testing; kept locally, not in Git |

**Source limitations.** Data comes from public e-GP search results, collected with project-defined keyword searches per domain. It is a sample, not national
coverage; `source_url` is the generic search page; 501 tenders were returned by the searches of more than one domain and 23 IDs have two
title versions (22 are truncations). Domain labels are these keyword-search collection labels (the e-GP portal itself gives only the procurement nature:
Goods, Works, Services) — they were not independently
verified against tender documents (`independent_document_validation: false` in the release manifest).

## Domain classification model

| Item | Value |
|---|---|
| Task | Multi-label: tender title → one or more of 10 procurement domains |
| Pipeline | `TfidfVectorizer(1–2 grams, max 15,000 features, min_df 2, max_df 0.95, sublinear tf, English stop words)` → `OneVsRestClassifier(LinearSVC(class_weight="balanced"))` |
| Input cleaning | lowercase, non-alphanumerics → space, collapse spaces |
| Split | 80/20, random_state 42: 8,466 train / 2,116 test tenders |
| Test results | micro F1 **0.935**, macro F1 **0.941**, weighted F1 0.935, Hamming loss 0.014 |
| 5-fold CV (train) | micro F1 0.927 ± 0.004, macro F1 0.930 ± 0.008 |
| Weakest domains | Hardware (F1 0.886), Software (0.895), IT Services (0.915; recall 0.86 on only 50 test tenders) |
| Release | `backend/ml_models/tenderiq_domain_classification_pipeline.pkl`, SHA-256 `88b8e60f…093b69`, scikit-learn 1.6.1 |

Metrics measure agreement with the keyword-search collection labels on held-out data. They are **not** independently validated real-world
accuracy, and the model is **not** an eligibility model: it only suggests domains. Eligibility matching in the platform is
rule-based (see `../docs`). Details: `model_evaluation/`, charts in `../visualizations/model_results/`.

### Production integration
The backend loads the released file only after verifying its SHA-256 and scikit-learn version, applies the same title
cleaning, and stores model suggestions with their LinearSVC decision margin (not a probability). Admin labels override
collection labels; model labels are suggestions only.

### Large intermediate artifacts
Training checkpoints (feature-engineering pickles, TF-IDF matrices, train/test splits, ~190 MB) are not part of this
repository. They were produced by the Colab notebooks under `MyDrive/TenderIQ-BD/` (`checkpoints/`, `data/checkpoints/`)
and can be regenerated by re-running the notebooks. The released model and its evaluation files are included
(`../backend/ml_models/`, `model_evaluation/`). `experiments/` is reserved for future experiments.
