# Repository inventory

Generated on 23 Nov 2026 from `git ls-files` (files committed in `main` up to `b4fa1d2`) plus the files
added in the TiQO documentation commit. SHA-256 prefixes (first 12
hex characters) identify the exact version of datasets, models, notebooks and other data files; source code
is identified by Git itself. Sizes are on-disk sizes at generation time.

## Summary

| Area | Files | Size |
|---|---|---|
| `(root)` | 4 | 33 KB |
| `backend` | 134 | 7.6 MB |
| `frontend` | 110 | 731 KB |
| `research` | 59 | 13 MB |
| `docs` | 12 | 208 KB |
| `visualizations` | 39 | 2.2 MB |
| **Total** | **358** | **24 MB** |

## Committed files

### `(root)`

| Path | Size | SHA-256 |
|---|---|---|
| `.gitignore` | 952 B |  |
| `INVENTORY.md` | this file |  |
| `PROJECT_STATUS.md` | 10 KB |  |
| `README.md` | 22 KB |  |

### `backend/`

#### `backend (top level)`

| Path | Size | SHA-256 |
|---|---|---|
| `backend/.env.example` | 2.4 KB |  |
| `backend/.gitignore` | 491 B |  |
| `backend/README.md` | 15 KB |  |
| `backend/alembic.ini` | 5.0 KB |  |
| `backend/pyproject.toml` | 665 B |  |
| `backend/pytest.ini` | 89 B |  |
| `backend/requirements-dev.txt` | 61 B | `419c69b63e46` |
| `backend/requirements.txt` | 804 B | `0ce85058b159` |

#### `backend/app`

| Path | Size | SHA-256 |
|---|---|---|
| `backend/app/__init__.py` | 0 B |  |
| `backend/app/api/__init__.py` | 0 B |  |
| `backend/app/api/cookies.py` | 1.8 KB |  |
| `backend/app/api/csrf.py` | 1.8 KB |  |
| `backend/app/api/deps.py` | 2.6 KB |  |
| `backend/app/api/routes/__init__.py` | 236 B |  |
| `backend/app/api/routes/admin.py` | 7.9 KB |  |
| `backend/app/api/routes/auth.py` | 3.2 KB |  |
| `backend/app/api/routes/chat.py` | 1.0 KB |  |
| `backend/app/api/routes/company.py` | 4.1 KB |  |
| `backend/app/api/routes/eligibility.py` | 1.5 KB |  |
| `backend/app/api/routes/health.py` | 747 B |  |
| `backend/app/api/routes/ml.py` | 1.7 KB |  |
| `backend/app/api/routes/tenders.py` | 2.9 KB |  |
| `backend/app/api/routes/tracking.py` | 1.3 KB |  |
| `backend/app/asgi.py` | 150 B |  |
| `backend/app/chat/__init__.py` | 108 B |  |
| `backend/app/chat/cues.py` | 2.0 KB |  |
| `backend/app/chat/entities.py` | 4.5 KB |  |
| `backend/app/chat/intent_model.py` | 4.0 KB |  |
| `backend/app/chat/intents.json` | 23 KB | `e34fbce3a035` |
| `backend/app/cli.py` | 8.2 KB |  |
| `backend/app/core/__init__.py` | 0 B |  |
| `backend/app/core/check_db.py` | 1.6 KB |  |
| `backend/app/core/config.py` | 5.1 KB |  |
| `backend/app/core/database.py` | 1.3 KB |  |
| `backend/app/core/errors.py` | 1.5 KB |  |
| `backend/app/core/logging.py` | 1.6 KB |  |
| `backend/app/core/passwords.py` | 881 B |  |
| `backend/app/core/tokens.py` | 2.9 KB |  |
| `backend/app/domain/__init__.py` | 201 B |  |
| `backend/app/domain/amounts.py` | 1.8 KB |  |
| `backend/app/domain/constants.py` | 4.3 KB |  |
| `backend/app/domain/csv_import.py` | 6.4 KB |  |
| `backend/app/domain/dates.py` | 1.3 KB |  |
| `backend/app/domain/domain_keywords.json` | 9.0 KB | `cb331b78a2f5` |
| `backend/app/domain/keyword_rules.py` | 3.2 KB |  |
| `backend/app/domain/matching.py` | 12 KB |  |
| `backend/app/domain/requirement_extraction.py` | 5.9 KB |  |
| `backend/app/domain/text.py` | 1.5 KB |  |
| `backend/app/main.py` | 4.3 KB |  |
| `backend/app/ml/__init__.py` | 96 B |  |
| `backend/app/ml/predictor.py` | 7.2 KB |  |
| `backend/app/models/__init__.py` | 1.1 KB |  |
| `backend/app/models/base.py` | 1.5 KB |  |
| `backend/app/models/chat.py` | 1.1 KB |  |
| `backend/app/models/company.py` | 5.8 KB |  |
| `backend/app/models/job.py` | 2.5 KB |  |
| `backend/app/models/matching.py` | 2.8 KB |  |
| `backend/app/models/scrape.py` | 2.3 KB |  |
| `backend/app/models/tender.py` | 9.2 KB |  |
| `backend/app/models/tracking.py` | 959 B |  |
| `backend/app/models/user.py` | 3.0 KB |  |
| `backend/app/pdf/__init__.py` | 93 B |  |
| `backend/app/pdf/extractor.py` | 4.3 KB |  |
| `backend/app/schemas/__init__.py` | 0 B |  |
| `backend/app/schemas/admin.py` | 4.0 KB |  |
| `backend/app/schemas/auth.py` | 1.8 KB |  |
| `backend/app/schemas/chat.py` | 841 B |  |
| `backend/app/schemas/common.py` | 1.0 KB |  |
| `backend/app/schemas/company.py` | 3.7 KB |  |
| `backend/app/schemas/match.py` | 966 B |  |
| `backend/app/schemas/tender.py` | 2.2 KB |  |
| `backend/app/schemas/tracking.py` | 425 B |  |
| `backend/app/scraping/__init__.py` | 75 B |  |
| `backend/app/scraping/egp_client.py` | 4.6 KB |  |
| `backend/app/scraping/egp_listing.py` | 7.8 KB |  |
| `backend/app/services/__init__.py` | 0 B |  |
| `backend/app/services/activity.py` | 1.1 KB |  |
| `backend/app/services/admin_service.py` | 4.4 KB |  |
| `backend/app/services/auth_service.py` | 8.0 KB |  |
| `backend/app/services/chat_service.py` | 30 KB |  |
| `backend/app/services/classification_service.py` | 2.2 KB |  |
| `backend/app/services/company_service.py` | 9.0 KB |  |
| `backend/app/services/dashboard_service.py` | 5.6 KB |  |
| `backend/app/services/import_service.py` | 6.8 KB |  |
| `backend/app/services/job_service.py` | 2.5 KB |  |
| `backend/app/services/match_service.py` | 5.7 KB |  |
| `backend/app/services/requirement_service.py` | 13 KB |  |
| `backend/app/services/scrape_service.py` | 15 KB |  |
| `backend/app/services/storage.py` | 2.9 KB |  |
| `backend/app/services/tender_service.py` | 8.4 KB |  |
| `backend/app/services/tracking_service.py` | 3.1 KB |  |
| `backend/app/workers/__init__.py` | 0 B |  |
| `backend/app/workers/pdf_worker.py` | 3.3 KB |  |

#### `backend/data`

| Path | Size | SHA-256 |
|---|---|---|
| `backend/data/tender_list_bangladesh.csv` | 5.4 MB | `ce232c78c8d7` |

#### `backend/deploy`

| Path | Size | SHA-256 |
|---|---|---|
| `backend/deploy/macos/com.tenderiq.egp-scrape.plist` | 906 B |  |

#### `backend/migrations`

| Path | Size | SHA-256 |
|---|---|---|
| `backend/migrations/README` | 38 B |  |
| `backend/migrations/env.py` | 1.7 KB |  |
| `backend/migrations/script.py.mako` | 704 B |  |
| `backend/migrations/versions/20261115_0001_initial_schema.py` | 24 KB |  |
| `backend/migrations/versions/20261123_0002_egp_scraper.py` | 4.2 KB |  |
| `backend/migrations/versions/20261123_0003_chatbot.py` | 1.4 KB |  |

#### `backend/ml_models`

| Path | Size | SHA-256 |
|---|---|---|
| `backend/ml_models/README.md` | 3.8 KB |  |
| `backend/ml_models/domain_labels.json` | 287 B | `ff64208c4256` |
| `backend/ml_models/tenderiq_domain_classification_pipeline.pkl` | 1.7 MB | `88b8e60f2c84` |

#### `backend/scripts`

| Path | Size | SHA-256 |
|---|---|---|
| `backend/scripts/guarded_import.py` | 4.0 KB |  |
| `backend/scripts/run_daily_scrape.sh` | 381 B |  |

#### `backend/storage`

| Path | Size | SHA-256 |
|---|---|---|
| `backend/storage/.gitkeep` | 0 B |  |

#### `backend/tests`

| Path | Size | SHA-256 |
|---|---|---|
| `backend/tests/__init__.py` | 0 B |  |
| `backend/tests/api/__init__.py` | 0 B |  |
| `backend/tests/api/conftest.py` | 5.8 KB |  |
| `backend/tests/api/test_auth.py` | 4.9 KB |  |
| `backend/tests/api/test_authorization.py` | 1.6 KB |  |
| `backend/tests/api/test_chat.py` | 4.8 KB |  |
| `backend/tests/api/test_company_and_tracking.py` | 4.0 KB |  |
| `backend/tests/api/test_csv_import.py` | 4.1 KB |  |
| `backend/tests/api/test_egp_scrape.py` | 8.6 KB |  |
| `backend/tests/api/test_health_and_config.py` | 1.5 KB |  |
| `backend/tests/api/test_migrations.py` | 947 B |  |
| `backend/tests/api/test_requirements_and_matching.py` | 6.5 KB |  |
| `backend/tests/api/test_tenders.py` | 3.2 KB |  |
| `backend/tests/helpers.py` | 1.4 KB |  |
| `backend/tests/unit/__init__.py` | 0 B |  |
| `backend/tests/unit/test_chat_nlu.py` | 3.4 KB |  |
| `backend/tests/unit/test_csv_import.py` | 3.9 KB |  |
| `backend/tests/unit/test_egp_client.py` | 2.5 KB |  |
| `backend/tests/unit/test_egp_listing.py` | 4.4 KB |  |
| `backend/tests/unit/test_keyword_rules.py` | 2.1 KB |  |
| `backend/tests/unit/test_matching.py` | 5.5 KB |  |
| `backend/tests/unit/test_ml_predictor.py` | 2.6 KB |  |
| `backend/tests/unit/test_pdf_extractor.py` | 1.7 KB |  |
| `backend/tests/unit/test_requirement_extraction.py` | 2.1 KB |  |
| `backend/tests/unit/test_schemas_storage_csrf.py` | 5.0 KB |  |
| `backend/tests/unit/test_text_dates_amounts.py` | 2.2 KB |  |
| `backend/tests/unit/test_tokens.py` | 1.2 KB |  |

### `frontend/`

#### `frontend (top level)`

| Path | Size | SHA-256 |
|---|---|---|
| `frontend/.env.example` | 288 B |  |
| `frontend/.gitignore` | 50 B |  |
| `frontend/README.md` | 13 KB |  |
| `frontend/components.json` | 408 B | `a2ff23316dce` |
| `frontend/index.html` | 504 B |  |
| `frontend/package-lock.json` | 97 KB | `4d020e09b19e` |
| `frontend/package.json` | 920 B | `9d9c0ccf68e9` |
| `frontend/tsconfig.app.json` | 690 B | `701c9e16e8fb` |
| `frontend/tsconfig.json` | 229 B | `a0f73022d6d3` |
| `frontend/tsconfig.node.json` | 408 B | `f92441d52810` |
| `frontend/vite.config.ts` | 324 B |  |

#### `frontend/public`

| Path | Size | SHA-256 |
|---|---|---|
| `frontend/public/favicon.svg` | 257 B |  |

#### `frontend/scripts`

| Path | Size | SHA-256 |
|---|---|---|
| `frontend/scripts/build_demo_data.py` | 2.2 KB |  |

#### `frontend/src`

| Path | Size | SHA-256 |
|---|---|---|
| `frontend/src/App.tsx` | 5.2 KB |  |
| `frontend/src/index.css` | 3.0 KB |  |
| `frontend/src/main.tsx` | 268 B |  |
| `frontend/src/vite-env.d.ts` | 202 B |  |

#### `frontend/src/components`

| Path | Size | SHA-256 |
|---|---|---|
| `frontend/src/components/charts/ColumnChart.tsx` | 2.0 KB |  |
| `frontend/src/components/charts/DonutChart.tsx` | 2.3 KB |  |
| `frontend/src/components/charts/HBarChart.tsx` | 1.4 KB |  |
| `frontend/src/components/chat/ChatWidget.tsx` | 8.8 KB |  |
| `frontend/src/components/chat/TiqoMark.tsx` | 1.2 KB |  |
| `frontend/src/components/common/ClosingIn.tsx` | 744 B |  |
| `frontend/src/components/common/ConfirmDialog.tsx` | 905 B |  |
| `frontend/src/components/common/DemoNotice.tsx` | 1010 B |  |
| `frontend/src/components/common/FileDropzone.tsx` | 2.6 KB |  |
| `frontend/src/components/common/PageHeader.tsx` | 868 B |  |
| `frontend/src/components/common/Pagination.tsx` | 1.3 KB |  |
| `frontend/src/components/common/StatCard.tsx` | 1.4 KB |  |
| `frontend/src/components/common/States.tsx` | 2.4 KB |  |
| `frontend/src/components/common/badges.tsx` | 4.0 KB |  |
| `frontend/src/components/layout/AppShell.tsx` | 7.9 KB |  |
| `frontend/src/components/layout/AuthLayout.tsx` | 2.4 KB |  |
| `frontend/src/components/layout/DemoBanner.tsx` | 533 B |  |
| `frontend/src/components/layout/FullPageLoader.tsx` | 489 B |  |
| `frontend/src/components/layout/Logo.tsx` | 1.0 KB |  |
| `frontend/src/components/layout/navigation.ts` | 2.2 KB |  |
| `frontend/src/components/match/EligibilityResult.tsx` | 4.0 KB |  |
| `frontend/src/components/tender/TenderListItem.tsx` | 2.5 KB |  |
| `frontend/src/components/ui/alert.tsx` | 946 B |  |
| `frontend/src/components/ui/badge.tsx` | 1.1 KB |  |
| `frontend/src/components/ui/button-link.tsx` | 491 B |  |
| `frontend/src/components/ui/button.tsx` | 1.9 KB |  |
| `frontend/src/components/ui/card.tsx` | 1.2 KB |  |
| `frontend/src/components/ui/checkbox.tsx` | 386 B |  |
| `frontend/src/components/ui/dialog.tsx` | 3.3 KB |  |
| `frontend/src/components/ui/form-field.tsx` | 1.2 KB |  |
| `frontend/src/components/ui/input.tsx` | 710 B |  |
| `frontend/src/components/ui/label.tsx` | 275 B |  |
| `frontend/src/components/ui/password-input.tsx` | 1.0 KB |  |
| `frontend/src/components/ui/progress.tsx` | 523 B |  |
| `frontend/src/components/ui/select.tsx` | 748 B |  |
| `frontend/src/components/ui/separator.tsx` | 250 B |  |
| `frontend/src/components/ui/skeleton.tsx` | 261 B |  |
| `frontend/src/components/ui/switch.tsx` | 817 B |  |
| `frontend/src/components/ui/table.tsx` | 1.3 KB |  |
| `frontend/src/components/ui/tabs.tsx` | 1.4 KB |  |
| `frontend/src/components/ui/textarea.tsx` | 399 B |  |
| `frontend/src/components/ui/toast.tsx` | 2.4 KB |  |

#### `frontend/src/config`

| Path | Size | SHA-256 |
|---|---|---|
| `frontend/src/config/env.ts` | 425 B |  |

#### `frontend/src/context`

| Path | Size | SHA-256 |
|---|---|---|
| `frontend/src/context/AuthContext.tsx` | 2.0 KB |  |

#### `frontend/src/hooks`

| Path | Size | SHA-256 |
|---|---|---|
| `frontend/src/hooks/useAsync.ts` | 1.5 KB |  |
| `frontend/src/hooks/useDocumentTitle.ts` | 179 B |  |

#### `frontend/src/lib`

| Path | Size | SHA-256 |
|---|---|---|
| `frontend/src/lib/csv.ts` | 1007 B |  |
| `frontend/src/lib/format.ts` | 1.8 KB |  |
| `frontend/src/lib/utils.ts` | 432 B |  |
| `frontend/src/lib/validation.ts` | 809 B |  |

#### `frontend/src/mocks`

| Path | Size | SHA-256 |
|---|---|---|
| `frontend/src/mocks/credentials.ts` | 236 B |  |
| `frontend/src/mocks/data/tenders.sample.json` | 276 KB | `0ad0167be97f` |
| `frontend/src/mocks/matching.ts` | 6.2 KB |  |
| `frontend/src/mocks/seed.ts` | 14 KB |  |
| `frontend/src/mocks/services.ts` | 25 KB |  |
| `frontend/src/mocks/store.ts` | 2.0 KB |  |

#### `frontend/src/pages`

| Path | Size | SHA-256 |
|---|---|---|
| `frontend/src/pages/admin/AdminDashboardPage.tsx` | 6.2 KB |  |
| `frontend/src/pages/admin/AdminTenderDetailsPage.tsx` | 9.8 KB |  |
| `frontend/src/pages/admin/DatasetImportPage.tsx` | 12 KB |  |
| `frontend/src/pages/admin/PdfUploadPage.tsx` | 12 KB |  |
| `frontend/src/pages/admin/RequirementReviewPage.tsx` | 16 KB |  |
| `frontend/src/pages/admin/TenderManagementPage.tsx` | 11 KB |  |
| `frontend/src/pages/admin/TenderStatisticsPage.tsx` | 6.5 KB |  |
| `frontend/src/pages/admin/UserManagementPage.tsx` | 5.8 KB |  |
| `frontend/src/pages/auth/AdminLoginPage.tsx` | 1.4 KB |  |
| `frontend/src/pages/auth/LoginForm.tsx` | 3.2 KB |  |
| `frontend/src/pages/auth/LoginPage.tsx` | 1.4 KB |  |
| `frontend/src/pages/auth/RegisterPage.tsx` | 5.7 KB |  |
| `frontend/src/pages/company/CompanyDocumentsPage.tsx` | 9.1 KB |  |
| `frontend/src/pages/company/CompanyProfilePage.tsx` | 23 KB |  |
| `frontend/src/pages/company/DashboardPage.tsx` | 9.3 KB |  |
| `frontend/src/pages/company/EligibilityPage.tsx` | 9.1 KB |  |
| `frontend/src/pages/company/TenderDetailsPage.tsx` | 10 KB |  |
| `frontend/src/pages/company/TenderDiscoveryPage.tsx` | 9.7 KB |  |
| `frontend/src/pages/company/TrackedTendersPage.tsx` | 6.6 KB |  |
| `frontend/src/pages/shared/NotFoundPage.tsx` | 1.0 KB |  |
| `frontend/src/pages/shared/SettingsPage.tsx` | 7.4 KB |  |

#### `frontend/src/routes`

| Path | Size | SHA-256 |
|---|---|---|
| `frontend/src/routes/ProtectedRoute.tsx` | 1.4 KB |  |
| `frontend/src/routes/paths.ts` | 933 B |  |

#### `frontend/src/services`

| Path | Size | SHA-256 |
|---|---|---|
| `frontend/src/services/api/index.ts` | 5.9 KB |  |
| `frontend/src/services/contracts.ts` | 3.6 KB |  |
| `frontend/src/services/http.ts` | 3.5 KB |  |
| `frontend/src/services/index.ts` | 1.4 KB |  |

#### `frontend/src/types`

| Path | Size | SHA-256 |
|---|---|---|
| `frontend/src/types/admin.ts` | 759 B |  |
| `frontend/src/types/auth.ts` | 500 B |  |
| `frontend/src/types/chat.ts` | 926 B |  |
| `frontend/src/types/common.ts` | 612 B |  |
| `frontend/src/types/company.ts` | 2.4 KB |  |
| `frontend/src/types/dashboard.ts` | 1.1 KB |  |
| `frontend/src/types/match.ts` | 904 B |  |
| `frontend/src/types/requirement.ts` | 1.3 KB |  |
| `frontend/src/types/tender.ts` | 1.6 KB |  |
| `frontend/src/types/tracking.ts` | 617 B |  |

### `research/`

#### `research (top level)`

| Path | Size | SHA-256 |
|---|---|---|
| `research/README.md` | 4.7 KB |  |

#### `research/datasets`

| Path | Size | SHA-256 |
|---|---|---|
| `research/datasets/collected_per_category/TenderIQ_EGP_Five_Categories_Master.csv` | 2.6 MB | `690857324451` |
| `research/datasets/collected_per_category/TenderIQ_EGP_Hardware_Master.csv` | 866 KB | `95fec5bc86dc` |
| `research/datasets/collected_per_category/TenderIQ_EGP_IT_Services_Master.csv` | 128 KB | `771c3b82c128` |
| `research/datasets/collected_per_category/TenderIQ_EGP_Medical_Equipment_Master.csv` | 631 KB | `a2f6110bef09` |
| `research/datasets/collected_per_category/TenderIQ_EGP_Software_Master.csv` | 492 KB | `585d737d533c` |
| `research/datasets/collected_per_category/TenderIQ_EGP_Vehicles_Transportation_Master.csv` | 718 KB | `03b9a44792d7` |
| `research/datasets/data_audit/phase4_data_audit.csv` | 241 B | `01f0f12f6ba1` |
| `research/datasets/data_audit/source_coverage_summary.csv` | 168 B | `73be9dc81126` |
| `research/datasets/data_audit/step68E_full_data_inventory.csv` | 238 B | `e66a08bb33ad` |
| `research/datasets/data_audit/step68F_dataset_schema_report.csv` | 3.8 KB | `0c55416cd569` |
| `research/datasets/manual_review/TenderIQ_Manual_Domain_Review.xlsx` | 47 KB | `02ab0a33160e` |
| `research/datasets/manual_review/manual_domain_verification.csv` | 106 KB | `e8f346d2a42f` |
| `research/datasets/manual_review/manual_review_workspace.csv` | 119 KB | `639e7470bbcd` |
| `research/datasets/manual_review/tender_document_evidence_tracker.csv` | 14 KB | `84ee4f072f09` |
| `research/datasets/processed_reports/conflict_validation_report.csv` | 852 B | `d7f20854e4ff` |
| `research/datasets/processed_reports/conflicting_duplicate_report.csv` | 44 KB | `05fafe5afe33` |
| `research/datasets/processed_reports/duplicate_resolution_report.csv` | 34 KB | `e5557c234915` |
| `research/datasets/processed_reports/duplicate_summary_report.csv` | 188 B | `aca434b44dcb` |
| `research/datasets/processed_reports/final_dataset_quality_report.csv` | 627 B | `5dc6a82d16b1` |

#### `research/model_evaluation`

| Path | Size | SHA-256 |
|---|---|---|
| `research/model_evaluation/evaluation_step67I/classification_report.json` | 2.4 KB | `183a0992c80d` |
| `research/model_evaluation/evaluation_step67I/domain_label_order.json` | 287 B | `ff64208c4256` |
| `research/model_evaluation/evaluation_step67I/evaluation_metrics.json` | 232 B | `41b25d6d8d05` |
| `research/model_evaluation/evaluation_step67I/invalid_title_records.csv` | 441 B | `c2254194c34b` |
| `research/model_evaluation/evaluation_step67I/split_metadata.json` | 531 B | `b5d0887c2f8f` |
| `research/model_evaluation/overfitting_check/overfitting_check.py` | 2.9 KB |  |
| `research/model_evaluation/overfitting_check/results.json` | 2.8 KB | `28efd4c1626b` |
| `research/model_evaluation/release_step67O/5fold_cv_results.csv` | 443 B | `3a622804a74e` |
| `research/model_evaluation/release_step67O/5fold_cv_summary.csv` | 215 B | `d61019d0525f` |
| `research/model_evaluation/release_step67O/domain_error_summary.csv` | 393 B | `87aaf63f522c` |
| `research/model_evaluation/release_step67O/domain_labels.json` | 287 B | `ff64208c4256` |
| `research/model_evaluation/release_step67O/final_metrics.json` | 153 B | `1d0caa6b8536` |
| `research/model_evaluation/release_step67O/model_error_records.csv` | 98 KB | `a6e1c0979bce` |
| `research/model_evaluation/release_step67O/release_manifest.json` | 363 B | `310fc4d9782f` |

#### `research/notebooks`

| Path | Size | SHA-256 |
|---|---|---|
| `research/notebooks/TenderIQ_Bangladesh_Data_Processing.ipynb` | 617 KB | `587cb12bbe99` |
| `research/notebooks/data_collection/Final_Scraping.ipynb` | 446 KB | `5a47fd4701f8` |
| `research/notebooks/data_collection/web_data_Scraping_P1.ipynb` | 354 KB | `bfdd23cdcd6c` |
| `research/notebooks/sequential/01_Data_Collection.ipynb` | 1006 KB | `aa3ae4b8b52e` |
| `research/notebooks/sequential/02_Dataset_Integration.ipynb` | 47 KB | `dffd5bc5de83` |
| `research/notebooks/sequential/03_Exploratory_Data_Analysis.ipynb` | 1.8 MB | `15a18f8aa221` |
| `research/notebooks/sequential/04_Data_Cleaning_Preprocessing.ipynb` | 501 KB | `0ef3bf532c02` |
| `research/notebooks/sequential/05_Feature_Engineering.ipynb` | 633 KB | `42a049ea1dad` |
| `research/notebooks/sequential/06_Domain_Analysis_ML_Preparation.ipynb` | 1.1 MB | `1e74e0ca6830` |
| `research/notebooks/sequential/07_ML_Classification_Evaluation.ipynb` | 512 KB | `b3a9d1df9eca` |
| `research/notebooks/sequential/08_Tender_Document_Evidence.ipynb` | 351 KB | `e6ddab2fedac` |
| `research/notebooks/sequential/09_Metadata_Intelligence.ipynb` | 259 KB | `d8d37ce27535` |
| `research/notebooks/sequential/README_original.md` | 3.4 KB |  |
| `research/notebooks/sequential/notebook_manifest.csv` | 2.2 KB | `8c44128e4e74` |

#### `research/reports`

| Path | Size | SHA-256 |
|---|---|---|
| `research/reports/DATASET_LINEAGE_AND_ML_REPRODUCIBILITY.md` | 8.6 KB |  |
| `research/reports/MODEL_OVERFITTING_CHECK.md` | 5.2 KB |  |
| `research/reports/metadata_intelligence/metadata_intelligence_report.md` | 3.7 KB |  |
| `research/reports/metadata_intelligence/metadata_summary.csv` | 323 B | `5e9d4f726157` |
| `research/reports/metadata_intelligence/step68N_final_validation_report.csv` | 420 B | `1ffb4502c96c` |
| `research/reports/metadata_intelligence/step68N_final_validation_summary.txt` | 968 B | `c6775a456311` |
| `research/reports/project_integration/TenderIQ_Data_Science_Final_Handover_Report.md` | 4.2 KB |  |
| `research/reports/project_integration/step68O_asset_inventory.csv` | 1.1 KB | `733d01b62095` |
| `research/reports/project_integration/step68O_model_release_inventory.csv` | 1.3 KB | `78db2b6fa3a7` |
| `research/reports/project_integration/step68O_project_release_manifest.json` | 2.1 KB | `9d3921e89d26` |
| `research/reports/project_integration/step68P_handover_status.json` | 397 B | `e8356fdd9db1` |

### `docs/`

#### `docs/api`

| Path | Size | SHA-256 |
|---|---|---|
| `docs/api/API.md` | 12 KB |  |

#### `docs/architecture`

| Path | Size | SHA-256 |
|---|---|---|
| `docs/architecture/README.md` | 1.9 KB |  |
| `docs/architecture/README_Diagram_Links.md` | 24 KB |  |
| `docs/architecture/TenderIQ Bangladesh — Architecture Proposal (MVP v1).md` | 45 KB |  |
| `docs/architecture/TenderIQ Bangladesh — Revised Architecture Proposal (MVP v1.1).md` | 83 KB |  |

#### `docs/chatbot`

| Path | Size | SHA-256 |
|---|---|---|
| `docs/chatbot/TIQO_CHATBOT.md` | 6.0 KB |  |

#### `docs (top level)`

| Path | Size | SHA-256 |
|---|---|---|
| `docs/colab_github_workflow.md` | 4.5 KB |  |

#### `docs/database`

| Path | Size | SHA-256 |
|---|---|---|
| `docs/database/README.md` | 3.1 KB |  |

#### `docs/operations`

| Path | Size | SHA-256 |
|---|---|---|
| `docs/operations/egp_scraper.md` | 5.2 KB |  |

#### `docs/project_overview`

| Path | Size | SHA-256 |
|---|---|---|
| `docs/project_overview/TenderIQ Bangladesh — Software Engineering Project Proposal.md` | 10 KB |  |

#### `docs/reports`

| Path | Size | SHA-256 |
|---|---|---|
| `docs/reports/BACKEND_IMPLEMENTATION_SUMMARY.md` | 10 KB |  |

#### `docs/user_guide`

| Path | Size | SHA-256 |
|---|---|---|
| `docs/user_guide/README.md` | 3.1 KB |  |

### `visualizations/`

#### `visualizations/architecture`

| Path | Size | SHA-256 |
|---|---|---|
| `visualizations/architecture/TenderIQ_1_Use_Case.drawio` | 15 KB |  |
| `visualizations/architecture/TenderIQ_3_System_Architecture.drawio` | 9.7 KB |  |
| `visualizations/architecture/TenderIQ_6_ER_Diagram.drawio` | 22 KB |  |
| `visualizations/architecture/TenderIQ_All_Diagrams.drawio` | 67 KB |  |

#### `visualizations/data_analysis`

| Path | Size | SHA-256 |
|---|---|---|
| `visualizations/data_analysis/cell_102_01_tender_distribution_across_10_categories.png` | 62 KB |  |
| `visualizations/data_analysis/cell_103_01_percentage_distribution_of_tender_categories.png` | 100 KB |  |
| `visualizations/data_analysis/cell_104_01_tender_distribution_by_procurement_method.png` | 45 KB |  |
| `visualizations/data_analysis/cell_105_01_top_15_organizations_by_tender_publication.png` | 233 KB |  |
| `visualizations/data_analysis/cell_106_01_top_10_tender_publishing_organizations.png` | 190 KB |  |
| `visualizations/data_analysis/cell_108_01_top_10_tender_publishing_organizations.png` | 54 KB |  |
| `visualizations/data_analysis/cell_109_01_top_10_tender_publishing_organizations.png` | 58 KB |  |
| `visualizations/data_analysis/cell_110_01_monthly_tender_publication_trend.png` | 46 KB |  |
| `visualizations/data_analysis/cell_111_01_monthly_tender_closing_trend.png` | 46 KB |  |
| `visualizations/data_analysis/cell_113_01_category_vs_procurement_method_analysis.png` | 87 KB |  |
| `visualizations/data_analysis/cell_114_01_unique_organizations_across_tender_categories.png` | 53 KB |  |
| `visualizations/data_analysis/cell_115_01_distribution_of_tender_submission_time.png` | 44 KB |  |
| `visualizations/data_analysis/cell_116_01_tender_publication_by_day_of_week.png` | 38 KB |  |
| `visualizations/data_analysis/cell_117_01_top_20_most_frequent_words_in_tender_titles.png` | 46 KB |  |
| `visualizations/data_analysis/cell_118_01_missing_data_pattern_across_tender_dataset.png` | 49 KB |  |
| `visualizations/data_analysis/cell_119_01_missing_data_percentage_by_column.png` | 70 KB |  |
| `visualizations/data_analysis/cell_168_01_feature_distribution.png` | 25 KB |  |
| `visualizations/data_analysis/cell_168_02_feature_distribution.png` | 22 KB |  |
| `visualizations/data_analysis/cell_293_01_yearly_tender_publication_trend.png` | 28 KB |  |
| `visualizations/data_analysis/cell_293_02_yearly_tender_publication_trend.png` | 34 KB |  |
| `visualizations/data_analysis/cell_293_03_yearly_tender_publication_trend.png` | 25 KB |  |
| `visualizations/data_analysis/cell_294_01_yearly_tender_publication_trend.png` | 26 KB |  |
| `visualizations/data_analysis/cell_294_02_yearly_tender_publication_trend.png` | 32 KB |  |
| `visualizations/data_analysis/cell_294_03_yearly_tender_publication_trend.png` | 25 KB |  |
| `visualizations/data_analysis/metadata_intelligence/monthly_tender_trend.png` | 114 KB |  |
| `visualizations/data_analysis/metadata_intelligence/submission_window_distribution.png` | 93 KB |  |
| `visualizations/data_analysis/metadata_intelligence/yearly_publication_trend.png` | 102 KB |  |
| `visualizations/data_analysis/visualization_index.csv` | 2.8 KB | `30ebaa99d31c` |

#### `visualizations/model_results`

| Path | Size | SHA-256 |
|---|---|---|
| `visualizations/model_results/cross_validation_5fold.png` | 63 KB |  |
| `visualizations/model_results/errors_per_domain.png` | 83 KB |  |
| `visualizations/model_results/overfitting_check.png` | 136 KB |  |
| `visualizations/model_results/per_domain_precision_recall_f1.png` | 100 KB |  |

#### `visualizations/workflow`

| Path | Size | SHA-256 |
|---|---|---|
| `visualizations/workflow/TenderIQ_2_System_Workflow.drawio` | 8.8 KB |  |
| `visualizations/workflow/TenderIQ_4_Activity.drawio` | 18 KB |  |
| `visualizations/workflow/TenderIQ_5_Sequence.drawio` | 9.1 KB |  |


## Local-only files (on the development Mac, not in Git)

These exist in the working folder but are excluded by `.gitignore` on purpose. They are listed so the published
repository can be told apart from the full local project. Contents of secret files are never recorded here.

| Path | Files | Size | Why it is not published |
|---|---|---|---|
| `backend/.env`, `frontend/.env` | 2 | — | Local configuration and secrets (database password, JWT key) |
| `backend/.venv/`, `frontend/node_modules/` | — | — | Installed dependencies; recreated with `pip install` / `npm install` |
| `frontend/dist/` | 67 | 1.3 MB | Build output; recreated with `npm run build` |
| `backend/.pytest_cache/`, `__pycache__/`, `.DS_Store`, `frontend/.vscode/` | — | — | Tool caches and editor settings |
| `backend/storage/private/` | 5 | 444 KB | Uploaded tender and company documents, scraper CSV snapshots (`scrapes/`) and the scraper log (`logs/`) |
| `backend/docs/` | 2 | 24 KB | Older copies; the published versions are `docs/api/API.md` and `docs/reports/BACKEND_IMPLEMENTATION_SUMMARY.md` |
| `backend/frontend-integration/` | 3 | 16 KB | Reference copy of the frontend HTTP client; the frontend itself is in `frontend/` |
| `data/raw/` (except the two entries below) | 66 | 49 MB | Original research archive (raw scraped files) |
| `data/raw/ml_split_step67H/` | 8 | 9.0 MB | Original train/test split of the released model, recovered from Colab, and `verify_released_model.py`; SHA-256 values are in `research/reports/DATASET_LINEAGE_AND_ML_REPRODUCIBILITY.md` |
| `data/raw/egp_probe.py` | 1 | 5 KB | One-off check of the e-GP search used to design the scraper |
| `research/notebooks/master_versions/` | 4 | 24 MB | Original master notebooks with outputs; the published copy is `research/notebooks/TenderIQ_Bangladesh_Data_Processing.ipynb` (outputs cleared) |
| `research/datasets/sample_tender_documents/` | 7 | 336 KB | Sample tender PDFs from the e-GP portal |
| `research/datasets/TenderIQ_Final_Master_Backup.csv` | 1 | 2.4 MB | Backup of the master dataset |
| `research/datasets/manual_review/tender_document_evidence_tracker_backup_before_step65.csv` | 1 | 8 KB | Backup taken before research step 65 |
| `docs/project_overview/…Software Engineering Project Proposal.docx` | 1 | 156 KB | Word original; the Markdown version is published |
