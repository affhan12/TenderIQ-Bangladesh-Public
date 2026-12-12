# Domain classification model

This folder contains the released model, copied unchanged from the TenderIQ-BD research release
(`checkpoints/step67A_ml_preparation_20261112_144305/step67O_domain_model_release/`):

| File | Purpose |
|---|---|
| `tenderiq_domain_classification_pipeline.pkl` | scikit-learn `Pipeline` (TF-IDF 1–2 grams → One-vs-Rest LinearSVC) |
| `domain_labels.json` | The 10 domain labels, in the model's output order |

Expected SHA-256 of the `.pkl` file:

```
88b8e60f2c849b07f317ea27f8b8b87042c37b7f5659660548d8112639093b69
```

Check it with `shasum -a 256 ml_models/tenderiq_domain_classification_pipeline.pkl`.

## Safety

* The backend computes the SHA-256 **before** unpickling and refuses to load a file whose hash does
  not match `ML_MODEL_SHA256`. Pickle files can run code when loaded, so only use this trusted release file.
* The model was trained with scikit-learn **1.6.1**; `requirements.txt` pins that version. With a different
  version the model is refused unless `ML_ALLOW_SKLEARN_VERSION_MISMATCH=true` (not recommended).
* If the model is missing or refused, the API still runs: CSV imports keep the collection labels and
  `GET /api/ml/status` reports why the model is unavailable.

## What the model does (and does not do)

* It suggests **tender domains from the tender title** (multi-label). It was trained on titles labelled
  by project-defined keyword searches (the domain whose search returned the tender — not an e-GP category); the
  reported test metrics (micro F1 0.935, macro F1 0.941) measure agreement with those labels, not independently
  verified real-world accuracy.
* Scores are LinearSVC **decision margins**, not probabilities. A domain is predicted when its margin is above 0.
* It does **not** decide company eligibility. Eligibility matching is rule-based and uses administrator-reviewed requirements.
* The model is used as provided; it is not retrained or modified by this backend.

## Training data: source and limitations

The model was trained on `backend/data/tender_list_bangladesh.csv` (11,117 rows, 10,582 unique tenders after cleaning;
SHA-256 `ce232c78c8d7c0f7239c30645d34fb6198c45e42b0f4d43a55da7c290d3e5141`).

* **Source:** tender notices published on the public search pages of the Bangladesh e-GP portal
  (<https://www.eprocure.gov.bd>), collected by category for this academic project. The `source_url` column holds
  the generic e-GP search page, not a link to each notice.
* **Coverage:** a keyword-search sample collected in late 2026, not complete national coverage; 501 tender IDs were returned by
  the searches of more than one domain and 23 have two title versions.
* **Labels:** the 10 domains were defined by the project; each has its own search keywords and a tender gets a
  domain when that domain's search returned it; they were not checked against the tender
  documents (`independent_document_validation: false` in the release manifest).
* **Content:** only public notice fields (title, organization, category, method, dates). Titles can contain place names
  and incidental names of people or equipment serial numbers exactly as published by the procuring entities.
* **Reuse:** the notices remain the publications of the respective government procuring entities and the e-GP portal.
  This repository does not grant any additional rights to the data; check the portal's terms before reusing it.
* **Reproducibility:** the training code is in `research/notebooks` (step 67M). The original train/test split files
  (8,466 / 2,116 tenders, random_state 42) were recovered and are kept locally (not in Git); with them the released
  model's test metrics were reproduced exactly. Retraining gives an equivalent but not identical model, because terms
  tied at the 15,000-feature limit are chosen differently per environment. Details and SHA-256 values:
  `research/reports/DATASET_LINEAGE_AND_ML_REPRODUCIBILITY.md`.
