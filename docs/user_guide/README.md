# User guide

A short guide to the two roles. Start the application as described in the [root README](../../README.md#running-the-application)
and open http://localhost:5173.

## Company users

1. **Register** at `/register` (company name, type, district, email, password). One account = one company.
2. **Complete the profile** (**Company Profile**): company details and business domains, past projects, financial years
   (turnover and liquid assets), credentials (trade licence, TIN, VAT, certifications).
3. **Upload supporting documents** (**Documents**): PDF, JPG or PNG, up to 10 MB, with a purpose such as trade licence or
   financial statement. Uploaded documents are recorded as uploaded, not verified.
4. **Find tenders** (**Tender Discovery**): search by text and filter by domain, procurement method, organization, open/closed status
   and publication or closing date.
5. **Check eligibility** (**Eligibility & Matches**, or from a tender's page) on an IT Services or Software tender once an administrator has completed its requirement review.
   Each requirement shows Pass, Fail, Missing or Unverified with an explanation:
   * *Missing* — the profile lacks the information (never counted as Fail);
   * *Unverified* — the profile meets it but no supporting document is uploaded;
   * *Pass* — the profile meets it and a matching document is uploaded.
   The result is preliminary and does not guarantee eligibility.
6. **Track tenders** (**Saved & Tracked**): save a tender, then move it through preparing → submitted → won / lost.
7. **Ask TiQO**: the round button at the bottom right opens the chat assistant. Ask in Bangla, Banglish or English (for example
   "Show open software tenders" or "1376331 er deadline kobe?"), or tap a suggested question. Tender links open the tender page.

## Administrators

Administrator accounts are created on the server: `python -m app.cli create-admin --email …`. Sign in at `/admin/login`.

1. **Import tenders** (**e-GP Dataset Import**): choose the CSV, review the preview, then import. Existing tenders are never overwritten.
2. **Correct domains** (**Tender Management**): set the domain of any tender; it overrides the collection label.
3. **Upload tender PDFs** (**Tender PDF Upload**) for IT Services / Software tenders. The worker (`python -m app.cli worker`) must
   be running; it extracts the text and proposes requirements.
4. **Review requirements** (**Requirement Review**): edit, approve or reject each proposed requirement using the page evidence, then
   mark the set complete. Only then can companies run the eligibility check.
5. **Manage users** (**Company Users**): activate or deactivate company accounts (deactivation ends their sessions).
6. **Monitor** with the dashboard and **Tender Statistics**.
7. **Tender details**: click a tender title in **Tender Management** to see all its domain labels with their source, the import
   records and the uploaded PDFs, with buttons to edit the domain, upload a PDF or review requirements.
8. **Ask TiQO** about pending reviews, the last scraper run, new tenders or deadlines; tender links open the tender details page.

API details for every action: [`docs/api/API.md`](../api/API.md).
