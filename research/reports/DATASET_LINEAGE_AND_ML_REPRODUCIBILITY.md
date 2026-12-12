# Dataset lineage and ML reproducibility

Verified on 22–23 Nov 2026 from the saved notebook outputs, the canonical dataset and the original train/test split
files. Figures below were recomputed, not copied, unless marked "notebook output".

## 1. Two separate collection efforts

The project contains two independent scraping efforts from the Bangladesh e-GP portal. They are **not** successive
versions of one dataset.

| | Earlier effort (not used for the final dataset) | Final effort (canonical) |
|---|---|---|
| Notebook | `research/notebooks/data_collection/Final_Scraping.ipynb` | `research/notebooks/TenderIQ_Bangladesh_Data_Processing.ipynb`, cells 0–85 |
| Schema | `serial_no, tender_details, procurement_title, organization_details, procurement_method, publishing_date, closing_date, tender_id, source` | `serial_no, tender_id, tender_title, organization, category, procurement_method, publication_date, closing_date, source_url` |
| Files | `TenderIQ_Final_Software_Hardware_IT_Construction_Medical.csv` (5,064), Electrical & Electronics (899), Telecommunication & Networking (1,011), Agriculture & Fisheries (1,325), Vehicles & Transportation (1,888) | 6 master files, below |
| Result | 10,187 rows; 9,500 after removing 687 duplicate rows (notebook output) | 11,117 rows, 10,583 unique tender IDs |
| Categories | 9, including Agriculture and Telecom | 10 project-defined domains (keyword groups) |

The 5,064-row file is kept locally as `research/datasets/TenderIQ_Final_Master_Backup.csv` (not in Git). Agriculture
and Telecom do not appear in the final dataset because the final effort collected different categories.

### Final effort: master files merged (notebook output, cell 84)

| Master file (`research/datasets/collected_per_category/`) | Rows |
|---|---|
| `TenderIQ_EGP_Five_Categories_Master.csv` | 5,129 |
| `TenderIQ_EGP_Hardware_Master.csv` | 1,943 |
| `TenderIQ_EGP_Medical_Equipment_Master.csv` | 1,401 |
| `TenderIQ_EGP_Vehicles_Transportation_Master.csv` | 1,392 |
| `TenderIQ_EGP_Software_Master.csv` | 1,004 |
| `TenderIQ_EGP_IT_Services_Master.csv` | 248 |
| **Merged, 0 exact duplicate rows removed** | **11,117** |

Collection method: keyword searches on the e-GP public tender search page, 10 result pages per keyword, with a
checkpoint after each page; records with empty titles were searched again and recovered where possible.

The merged file is the canonical dataset `backend/data/tender_list_bangladesh.csv`
(SHA-256 `ce232c78c8d7c0f7239c30645d34fb6198c45e42b0f4d43a55da7c290d3e5141`).

## 2. From records to ML tenders

| Step | Count | Source |
|---|---|---|
| Rows in the canonical dataset | 11,117 | recomputed |
| Unique tender IDs | 10,583 | recomputed |
| IDs appearing more than once | 501 (534 extra rows) | notebook cells 125–134 |
| — same tender returned by keyword searches of several domains (multi-label) | 478 | notebook output |
| — same ID with differing titles (mostly truncations) | 23 | notebook output |
| Excluded from ML: tender `184635`, title is only the character "Â" (encoding error) | 1 | recomputed |
| Tenders used for ML | **10,582** | recomputed |

No rows were deleted because of a repeated ID. The backend import keeps every valid row as a source record and
rejects the same "Â" row, so the backend and the ML dataset agree.

Other checks recorded in the notebook: 0 invalid publication or closing dates, 0 closing dates before publication;
`submission_window_days` is present for all 11,117 rows (mean 17.74 days, median 15.13, min 5.96, max 151.13;
cells 137, 140, 153). An earlier check in cell 136 compared values the wrong way and reported 9,781 mismatches;
cell 137 corrected it to 0. One-hot encoding of the 7 procurement methods (18 columns, cell 165) was an experiment
and was removed again in cell 166; it is not used by the released model.

## 3. Labels

**The 10 domains were defined by the project, not by the e-GP portal.** Each domain has its own list of search
keywords (for example "Construction & Civil Works": "Construction", "Road Construction", "Bridge Repair", … — notebook
cell 69). A tender was labelled with a domain when a keyword search for that domain returned it. The e-GP result list
itself only gives the procurement nature (Goods, Works, Services, Physical Services), which forms the part after " - "
in `category` (for example `Hardware - Goods`). The domain label is the part before " - ".

Consequence for the metrics: titles often contain the search keyword, so the classifier partly re-learns the keyword
rules that produced the labels. The metrics show how well the model reproduces these keyword-search labels on unseen
tenders; they are not a measure of agreement with independently assigned categories. In the test set,
2,019 tenders have one label, 86 have two and 11 have three. Recomputed: **all 10,582 label rows in the split files
match the canonical dataset exactly (0 mismatches).** The labels were not checked against tender documents; a manual
review of 270 uncertain tenders was started but only 1 tender was verified (notebook cells 219–229).

## 4. Train/test split

Created in notebook step 67H with `iterstrat` `MultilabelStratifiedShuffleSplit(test_size=0.20, random_state=42)`.
The original split files were recovered from the Colab checkpoint
`MyDrive/TenderIQ-BD/checkpoints/step67A_ml_preparation_20261112_144305/` and are kept locally in
`data/raw/ml_split_step67H/` (not in Git).

| File | Rows | SHA-256 |
|---|---|---|
| `X_train.csv` | 8,466 | `c5c7e676c1b24eb678c661418d8bb1670a20a9697c608bcad8d16e87b106d9b6` |
| `X_test.csv` | 2,116 | `3e84d5e882390856cf23c11713e775103fd139b2dd1b12dfb30e80c0beb9ce95` |
| `Y_train.csv` | 8,466 | `ce7928f53c47f66fa96f9aa910ef9cf27cdb05fc9ffb603c21d0f183fe7f4d32` |
| `Y_test.csv` | 2,116 | `036629e27e8a954806dd66a9039b82d184ea65db0bbb296ec269ffb1f19996f8` |
| `df_ml_working_dataset.csv` | 10,582 | `436d405a87b412e005284c7d2c16125ee0586baf7a9ae9d5667ac7d5a31dd600` |
| `domain_label_order.json` | 10 labels | `ff64208c4256c10e8bfc81e006184e6e1c38ba0b0ab72ef569e4b8a0129e5d29` (same as `backend/ml_models/domain_labels.json`) |
| `split_metadata.json` | — | `b5d0887c2f8fe99277f84cbd49db3c0060569948c22de2c7bda777c786cff363` |

Recomputed: no tender ID is in both sets; train and test together are exactly the 10,582 ML tenders.

## 5. Released model: verification

Model `backend/ml_models/tenderiq_domain_classification_pipeline.pkl`,
SHA-256 `88b8e60f2c849b07f317ea27f8b8b87042c37b7f5659660548d8112639093b69`.

**Evaluation reproduced exactly.** Predicting `X_test` with the released model gives, on scikit-learn 1.6.1 (development
Mac) and 1.9.1 alike:

| Metric | Recorded (`final_metrics.json`) | Recomputed |
|---|---|---|
| Micro F1 | 0.934903 | 0.934903 |
| Macro F1 | 0.940825 | 0.940825 |
| Weighted F1 | 0.935143 | 0.935143 |
| Hamming loss | 0.013847 | 0.013847 |
| Subset accuracy | 0.8819 (notebook output) | 0.881853 |

Per-domain F1 also matches: Construction 0.9421, Electrical 0.9427, Hardware 0.8858, IT Services 0.9149, Industrial
Machinery 0.9648, Medical Equipment 0.9786, Office Equipment 0.9372, Pharmaceuticals 1.0000, Software 0.8954,
Vehicles 0.9468.

**Trained on the training split only.** The IDF values stored in the model match document frequencies computed on
the 8,466 training titles exactly (and not on train + test), so test data was not used for fitting.

**Retraining gives an equivalent, not identical, model.** Refitting the same pipeline on `X_train` gives micro F1
0.9350 and macro F1 0.9390 (scikit-learn 1.9.1); 21 of 21,160 test label decisions differ. The cause was traced:

* After `min_df`/`max_df` there are 30,308 candidate terms; `max_features=15000` keeps the most frequent.
* 12,480 terms occur more than 3 times and are always kept (all are in the released vocabulary).
* 5,007 terms occur exactly 3 times and compete for the remaining 2,520 places. Which tied terms are kept depends
  on the sort order of the numerical library, which differs between environments (it also differed on the Mac with
  scikit-learn 1.6.1).

The released model stores its exact vocabulary, so the backend always gives the same predictions. To make future
retraining exactly repeatable, the vocabulary should be fixed (for example by saving it, or by a deterministic
tie-break) — see `PROJECT_STATUS.md`.

How to re-run the check (reads files only): `data/raw/ml_split_step67H/verify_released_model.py`, from `backend/`
with its virtual environment.

## 6. Limitations

* The dataset is a keyword- and category-driven sample of the e-GP portal, not complete coverage.
* Labels come from project-defined keyword searches, not from portal categories or verified tender content.
* Model metrics measure agreement with those keyword-search labels on held-out data.
