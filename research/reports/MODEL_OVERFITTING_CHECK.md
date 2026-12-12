# Overfitting check of the released domain model

Checked on 23 Nov 2026 with the released model
(`backend/ml_models/tenderiq_domain_classification_pipeline.pkl`, SHA-256 `88b8e60f…093b69`) and the original
train/test split (8,466 / 2,116 tenders, kept locally in `data/raw/ml_split_step67H/`). All numbers below were
computed in this check; the script is `research/model_evaluation/overfitting_check/overfitting_check.py`.

Model: TF-IDF (1–2 grams, `min_df=2`, `max_df=0.95`, `max_features=15000`, `sublinear_tf`) → One-vs-Rest
LinearSVC (`C=1`, `class_weight="balanced"`).

## Verdict

**No harmful overfitting.** The model fits the training titles almost perfectly (micro F1 0.992) and scores
0.935 on unseen test tenders. This gap of about 6 points is normal for a linear text classifier with thousands of
features, and the checks below show it does not hurt generalisation: more regularisation lowers the validation
score, cross-validation is stable, and the test score keeps rising with more data.

Two qualifications matter more than the gap:

1. **About 16% of test tenders repeat a training title word for word.** Without them the test micro F1 is
   **0.927**, the same as cross-validation. 0.927 is the better estimate for genuinely new titles.
2. **The labels come from the project's keyword searches** (see `DATASET_LINEAGE_AND_ML_REPRODUCIBILITY.md`).
   Titles often contain the search keyword, so the scores measure how well the model reproduces those labels, not
   independently verified accuracy.

## 1. Training vs test

| | Micro F1 | Macro F1 | Hamming loss |
|---|---|---|---|
| Training split (8,466) | 0.992 | 0.993 | 0.0017 |
| Test split (2,116) | 0.935 | 0.941 | 0.0138 |

## 2. Cross-validation on the training split

Same settings, 5 folds (shuffled, `random_state=42`): training folds 0.992, validation folds **0.926 ± 0.005**
(range 0.922–0.935). The small spread means the score does not depend on a lucky split.

## 3. Regularisation (validation curve)

![Learning curve and validation curve](../../visualizations/model_results/overfitting_check.png)

| C | Train (CV) | Validation (CV) | Gap |
|---|---|---|---|
| 0.01 | 0.871 | 0.838 | 0.034 |
| 0.03 | 0.912 | 0.867 | 0.045 |
| 0.1 | 0.954 | 0.899 | 0.054 |
| 0.3 | 0.977 | 0.917 | 0.060 |
| **1 (released)** | **0.992** | **0.926** | 0.066 |
| 3 | 0.997 | 0.927 | 0.070 |
| 10 | 0.998 | 0.926 | 0.072 |

Stronger regularisation (smaller C) narrows the gap but lowers the validation score; C = 1 to 3 is the plateau.
If the model were overfitting harmfully, a smaller C would raise the validation score. The released C = 1 is at the
optimum (C = 3 is 0.001 higher, within the fold spread).

## 4. Learning curve

| Training tenders | Train | Test |
|---|---|---|
| 846 (10%) | 0.995 | 0.850 |
| 1,693 (20%) | 0.994 | 0.881 |
| 3,386 (40%) | 0.993 | 0.910 |
| 5,079 (60%) | 0.992 | 0.923 |
| 6,772 (80%) | 0.991 | 0.929 |
| 8,466 (100%) | 0.992 | 0.935 |

The test score is still rising at the full training size, so the model is limited by the amount of data, not by
memorising it. More labelled tenders should improve it further.

## 5. Repeated titles between training and test

336 of the 2,116 test tenders (15.9%) have exactly the same title (lower-cased) as a training tender. They are
different tenders with different IDs; procuring entities reuse titles such as "Supply of medicine".

| Test subset | Tenders | Micro F1 | Macro F1 |
|---|---|---|---|
| All | 2,116 | 0.935 | 0.941 |
| Title also in training | 336 | 0.980 | 0.983 |
| Title not in training | 1,780 | **0.927** | **0.931** |

Repeated titles are common in real use too, so the reported 0.935 is not wrong, but 0.927 is the fair figure for
new wording.

## 6. Per domain

| Domain | Train F1 | Test F1 | Gap |
|---|---|---|---|
| Construction & Civil Works | 0.996 | 0.942 | 0.054 |
| Electrical & Power Equipment | 0.990 | 0.943 | 0.047 |
| Hardware | 0.984 | 0.886 | 0.099 |
| IT Services | 0.995 | 0.915 | 0.080 |
| Industrial Machinery | 0.999 | 0.965 | 0.034 |
| Medical Equipment | 0.998 | 0.979 | 0.019 |
| Office Equipment & Furniture | 0.992 | 0.937 | 0.055 |
| Pharmaceuticals & Medical Supplies | 0.997 | 1.000 | −0.003 |
| Software | 0.982 | 0.895 | 0.087 |
| Vehicles & Transportation | 0.997 | 0.947 | 0.051 |

The largest gaps are Hardware, Software and IT Services. On the test split Hardware has 36 missed and 55 extra
labels (389 tenders), Software 17 missed and 26 extra (201), IT Services 7 missed and 1 extra (50 — a small class, so
each error moves its F1 a lot). Direct swaps of one domain for another are rare: only 41 cases in the whole test
split, the most common being Hardware → Electrical & Power Equipment (5). Most errors are an extra or a missing label,
and 44 test tenders get no domain at all (no margin above 0).

## Recommendations

* Keep the released model; changing C would not help.
* Report test micro F1 0.935 together with 0.927 on titles not seen in training.
* Gains are most likely from more and better-labelled data (the daily scraper adds tenders, but its labels are
  keyword rules, see `docs/operations/egp_scraper.md`), especially for Hardware, Software and the small IT Services class.
* For a future retraining, split by distinct title (or group repeated titles) so the test set measures new wording.
