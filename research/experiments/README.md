# Experiments

Ideas that were tested and **not** released, kept with their results so the decisions can be explained.

| Experiment | Result | Decision |
|---|---|---|
| [Organization name as a second model feature](ORGANIZATION_FEATURE_EXPERIMENT.md) | Slightly better on the usual test split, worse on organizations the model has not seen | Not released; the model stays title-only |
| [Feature importance of the domain model](FEATURE_IMPORTANCE.md) | Most top features are the scraping search keywords; some are substring matches (e.g. "sherpur" for Software) | Documented as label noise from keyword collection |
