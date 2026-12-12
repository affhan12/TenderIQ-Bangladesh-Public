# Experiment: organization name as a second feature (23 Nov 2026)

**Question.** Does adding the procuring organization's name to the tender title improve domain classification?

**Setup.** Same 80/20 multi-label stratified split (`random_state=42`) as the notebook. Both models: TF-IDF
(1–2 grams) + One-vs-Rest Linear SVC (`class_weight="balanced"`). The organization name was cleaned like the title
and given its own TF-IDF (`min_df=5`, 2,000 features) inside a `ColumnTransformer`. A 5-fold `GroupKFold` grouped by
organization measures performance on organizations the model has never seen. The comparison used the 5,000-feature
experiment model of notebook Part 13, not the released 15,000-feature model.

| Model | Train micro F1 | Test micro F1 | Test macro F1 | IT Services F1 | Software F1 | Unseen-organization CV micro F1 |
|---|---|---|---|---|---|---|
| Title only | 0.9839 | 0.9237 | 0.9210 | 0.8350 | 0.8393 | **0.8829** ± 0.0063 |
| Title + organization | 0.9904 | 0.9288 | 0.9255 | 0.8544 | 0.8460 | 0.8723 ± 0.0067 |

**Findings.**

* On the usual split the gain is small (+0.005 micro F1), inside the normal variation between folds (≈0.006).
  The IT Services gain (+0.019) rests on only 50 test tenders.
* On organizations the model has not seen, adding the organization makes the model **worse** (−0.011): it
  memorises organization names instead of learning from the title.
* Both models score about 0.04 lower on unseen organizations than on the random split, so part of the usual test
  score comes from similar titles of the same organizations.

**Decision.** Not released. The model stays title-only; the organization is used for search and filtering instead.
New tenders from the daily scraper and other sources often come from organizations not in the training data.
