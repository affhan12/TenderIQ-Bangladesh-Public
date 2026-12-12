# TiQO — the TenderIQ chat assistant

TiQO answers short questions about tenders, deadlines, requirements, eligibility and saved tenders, in **Bangla,
Banglish and English**. It is used by company users and administrators from the round button at the bottom right
of every signed-in page.

TiQO does **not** use a large language model or any external API. It combines a small intent classifier trained on
the project's own example questions with rules, and every figure in an answer is read from the TenderIQ database.

## How a message is answered

```mermaid
flowchart LR
    M[Message] --> C{Cue rule?<br/>tender ID + keyword}
    C -- yes --> I[Intent]
    C -- no --> L[Intent model<br/>TF-IDF + LinearSVC]
    L -- "margin ≥ −0.3" --> I
    L -- "margin < −0.3" --> U[Not understood:<br/>'did you mean' + suggestions]
    I --> E[Entities: tender IDs, domain,<br/>days, search term, Bangla?]
    E --> H[Handler reads the database]
    H --> R[Reply + tender links + suggestions]
    R --> S[(chat_messages)]
```

| Step | Code | What it does |
|---|---|---|
| Normalisation | `app/chat/intent_model.py` `normalize()` | Lower-case, Bangla digits → ASCII, keeps Bangla script (U+0980–U+09FF) |
| Cue rules | `app/chat/cues.py` | A message with a tender ID and a requirement, eligibility or deadline keyword is decided by rule (confidence reported as 1.0) |
| Intent model | `app/chat/intent_model.py` | Character (2–5, word-bounded) + word (1–2) TF-IDF → LinearSVC, trained at start-up from `app/chat/intents.json` |
| Threshold | `DEFAULT_THRESHOLD = -0.3` | Below this decision margin the message is treated as not understood |
| Entities | `app/chat/entities.py` | e-GP tender IDs, domain names (with Banglish/Bangla forms), number of days, a free search term, and whether the message has Bangla script |
| Answers | `app/services/chat_service.py` | One handler per intent, using the same services as the web pages |
| API | `app/api/routes/chat.py` | `POST /api/chat`, `GET /api/chat/suggestions`, `GET /api/chat/history` |
| Storage | `app/models/chat.py`, migration `0003_chatbot` | Every exchange (message, intent, margin, reply, time) is stored per user |
| UI | `frontend/src/components/chat/ChatWidget.tsx`, `TiqoMark.tsx` | Floating panel, suggestion chips, tender links; a fresh conversation on every page load or sign-in |

Replies are always in English (professional tone, decided 6 Dec 2026); questions in English, Banglish or Bangla are understood. Suggestion chips are in formal English.

## Intents

`intents.json` holds **606 example questions** for 16 intents (131 of them in Bangla script, the rest in English and
Banglish).

| Intent | Examples | Answer | Who |
|---|---|---|---|
| `greeting` | 40 | Introduction | all |
| `help` | 45 | What TiQO can do (role-specific) | all |
| `search_tenders` | 54 | Open tenders by domain or search term, closing soonest first | all |
| `tender_deadline` | 37 | Closing time of a tender ID and days left | all |
| `tender_details` | 38 | Organization, method, dates, domains of a tender ID | all |
| `closing_soon` | 38 | Open tenders closing within N days (default 7) | all |
| `new_tenders` | 38 | Tenders published today (or in the last N days) | all |
| `required_documents` | 35 | Reviewed requirements of a tender ID | all |
| `how_to_apply` | 35 | Bids are submitted on e-GP (link) | all |
| `faq_labels` | 37 | Meaning of the eligibility labels | all |
| `thanks` | 33 | Short reply | all |
| `my_eligibility` | 37 | Latest eligibility result for a tender ID | company users |
| `my_tracked` | 33 | Saved and tracked tenders | company users |
| `admin_pending_reviews` | 30 | Tenders waiting for requirement review, proposed requirements, failed extraction jobs | administrators |
| `admin_scraper_status` | 31 | Last daily scraper run and the number of unclassified tenders | administrators |
| `out_of_scope` | 45 | Polite refusal with suggestions | all |

### Domain search and title evidence

Domain labels of the original dataset are **collection labels**: a tender got the domain whose e-GP keyword search
returned it, and the portal's search also matches text outside the title. Of the 1,004 tenders collected with the
Software search, 643 have a Software keyword in the title and 361 do not (113 of them are construction work).

For a domain question TiQO therefore lists only open tenders whose **title** matches that domain's keyword rules
(`app/domain/domain_keywords.json`) and only counts the others ("N more are labelled Software only because the e-GP
keyword search returned them"). "System Development" and "System Integration" are too generic to count on their own
(for example "Grid Power Evacuation System Development Project" is power work). The Tender Discovery page still
filters by the stored labels.

## Evaluation

5-fold stratified cross-validation on the 606 examples (`random_state=42`), recomputed on 23 Nov 2026:

| Measure | Result |
|---|---|
| Intent model alone, accuracy | 0.809 |
| In-scope examples (561): answered at threshold −0.3 | 500 |
| … of the answered, correct intent | 89.2% |
| … not understood (asked to rephrase, shown suggestions) | 61 |

The example set is small and written by the project team, so these figures describe the examples, not real user
traffic. The stored `chat_messages` are the basis for improving the examples later.

## Limitations

* Only the 16 intents above; follow-up questions do not use earlier messages ("and the next one?" is not understood).
* Answers are only as good as the stored data: deadlines and labels come from the e-GP listing and the dataset.
* Eligibility answers repeat the preliminary result of the eligibility check; they are not a guarantee.
* TiQO does not submit bids or change any data.
* Conversations are stored with the user ID; there is no UI yet to view or delete them (`GET /api/chat/history`
  returns the user's own recent messages).

## Changing the examples

Add or edit questions in `backend/app/chat/intents.json`, then run `pytest tests/unit/test_chat_nlu.py tests/api/test_chat.py`
and restart the API (the model is trained when the first message arrives after start-up).

## Update 6 Dec 2026: 22 intents, follow-up context, suggestions after every reply

* **New questions (5 intents):** `recommend_tenders` (ranked tenders with reasons), `verification` (company: its document status; administrator: the verification queue), `bid_checklist` (steps done and left for a tender), `eligibility_help` (company PDF upload, self-review, review requests), `account_help` (verification code, forgot password). Questions about company review requests were added to `admin_pending_reviews`; questions about one's own deadlines to `my_tracked` (it now lists the next deadlines).
* **Follow-up context:** each answer about exactly one tender stores its e-GP ID (`chat_messages.context_tender`, migration `0010_chat_context`). For 30 minutes, a deadline / details / eligibility / requirements / checklist question without an ID uses that tender ("1400002 er details dao" → "eta te ki ki lagbe?").
* **Suggestions after every reply:** three or four next questions that fit the answer (e.g. after details: eligibility, documents, checklist for the same tender), instead of only at the start.
* **Keyword cues without an ID:** password / OTP / verification code → `account_help`; checklist → `bid_checklist`; verified / verification → `verification`; recommend / suggest → `recommend_tenders`.
* **Model:** character n-grams 1-4 and word unigrams (word bigrams added noise with more intents).

| 5-fold stratified CV (`random_state=42`) | Before (17 intents, 648 examples) | After (22 intents, 1,056 examples) |
|---|---|---|
| Intent model alone | 0.789 | 0.793 |
| Model + cue rules | 0.812 | 0.805 |

Weakest intent remains `out_of_scope` (off-topic questions vary without limit); unclear messages still get "did you mean" suggestions.

