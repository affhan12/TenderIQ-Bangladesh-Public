# AI Usage Statement

This project was built with the help of AI tools, as allowed by the course supervisor. This statement
lists which tools were used, for what, and how the work was checked.

## Tools used

| Tool | Provider | Used for |
|---|---|---|
| Claude (Claude app, coding assistant) | Anthropic | Writing and changing backend and frontend code, tests, database migrations, documentation, report drafts and diagrams; explaining code and errors |
| [Add any other tool you used, e.g. ChatGPT] | [Provider] | [What you used it for] |

## Done by the student

- Project idea, scope and the choice of features for TenderIQ Bangladesh.
- Collecting the tender data from the e-GP portal and building the dataset (Google Colab notebooks in `research/`).
- Defining the 10 procurement domains and their keyword groups; training and evaluating the domain classification model.
- Every design decision during development (for example: MySQL, the eligibility labels, no external AI API for the chatbot,
  the TiQO name and languages, company verification rules, which features to build first).
- Running, testing and checking every change on the development Mac (backend tests, frontend build, browser tests),
  reviewing the results and approving each step before it was committed.

## Done with AI assistance

- Most of the FastAPI backend, the React frontend, the automated tests and the Alembic migrations were written by the AI
  assistant from the student's requirements and decisions, then run and checked by the student.
- Documentation (README, status, API and database documents), the SRS and design-model reports and the UML/ERD diagrams
  were drafted with the AI assistant from the implemented code.

## Repository history

This public repository was created from the final project files in topic-based commits, as requested by the supervisor.
The full development history (including commits that name the AI assistant as co-author) is kept in the private
repository `affhan12/TenderIQ-Bangladesh` and can be shown on request.

## References

- Anthropic. *Claude* [AI assistant]. https://www.anthropic.com/claude (used November–December 2026).
