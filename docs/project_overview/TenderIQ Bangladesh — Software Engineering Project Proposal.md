# TenderIQ Bangladesh — Software Engineering Project Proposal

Nov 15, 2026 · @MD AFFHAN ANWAR BHUIYAN

|  |  |
| --- | --- |
| **Project Title** | TenderIQ Bangladesh: An AI-Powered B2B Tender Intelligence and Procurement Opportunity Platform |
| **Course** | SE-331 \[Course Title\] |
| **Team Members** | Member 1 (\[Student ID\]), Member 2 (\[Student ID\]) |
| **Supervisor** | \[Supervisor Name\], \[Designation\] |
| **Department** | Department of Software Engineering, \[University Name\] |
| **Submission** | December 2026 |

## 1. Introduction

### 1.1 Background

Most government procurement in Bangladesh is published and processed through the national electronic Government Procurement (e-GP) portal, managed by the Bangladesh Public Procurement Authority (BPPA) \[1\]\[2\]. Thousands of tenders are published across sectors such as construction, medical equipment, IT services and software. Each tender has eligibility conditions, such as experience, turnover, licences and certifications, that a company must meet before bidding.

As earlier work on this project, the team has already scraped tender records from the e-GP portal, built a tender dataset, and trained a machine learning model that classifies tenders into ten procurement domains. This proposal covers the next stage: building the TenderIQ web platform on top of that work.

### 1.2 Problem Statement

Companies, especially small and medium-sized firms, search the e-GP portal manually to find tenders that suit their business. Eligibility requirements are written inside long PDF tender documents, so companies must read each document and compare it with their own records by hand. This process is slow, repetitive and easy to get wrong. No simple tool exists that both finds relevant tenders and clearly explains whether a company may qualify.

### 1.3 Motivation

Faster and clearer tender discovery can help companies spend their time on bids they have a realistic chance of winning, and can encourage wider participation in public procurement. The project also gives the team practical experience in combining web development, databases and machine learning into one working system.

### 1.4 Objectives

1. To build a web platform where companies can register and maintain a business profile (domains, past projects, financial capacity, licences and certifications).
2. To provide tender discovery with search and filtering across ten procurement domains.
3. To integrate the existing ML classification model to suggest the domain of each tender.
4. To let an administrator upload tender PDF documents and extract eligibility requirements, with administrator review.
5. To compare a company's profile with a tender's reviewed requirements and give a preliminary result: **Relevant**, **Possibly Relevant** or **Not Eligible**, with a clear explanation.

### 1.5 Proposed Solution

TenderIQ Bangladesh will be a web application with a React frontend, a FastAPI (Python) backend and a MySQL 8 database. The existing tender dataset will be imported into the database, and the trained ML model will run inside the backend to tag tenders by domain.

The main workflow is:

1. A company creates its profile.
2. The company searches and filters tenders.
3. For selected tenders, an administrator uploads the tender PDF.
4. The system extracts text and proposes eligibility requirements, such as experience, turnover and certificates.
5. The administrator reviews and confirms the proposed requirements.
6. The matching module compares the confirmed requirements with the company's profile and shows the result with reasons.

**AI/ML features:**

- domain classification of tenders using the existing TF-IDF and Linear SVM model;
- rule-based extraction of requirements from tender documents;
- explainable, rule-based matching.

Missing company information is never treated as a failure. Results based on self-reported company data are clearly marked as preliminary and unverified.

### 1.6 Scope of the Project

| In scope (MVP, December 2026) | Future work |
| --- | --- |
| Company registration, login and profile management | Email verification and team accounts |
| Tender search and filtering across 10 domains | Automatic collection of new tenders |
| Domain suggestion using the existing ML model | Retraining the model with verified labels |
| Admin PDF upload and text extraction for text-based PDFs | OCR for scanned PDFs |
| Rule-based requirement extraction with admin review | AI (LLM)-assisted extraction |
| Preliminary matching for **IT Services** and **Software** tenders | Matching for all 10 domains |
| Local deployment using Docker | Cloud deployment and alerts |

### 1.7 Expected Outcomes

- A working web platform for tender discovery, company profiles, document upload, requirement review and preliminary matching.
- Practical use of the existing e-GP dataset and ML model inside a real application.
- Clear, explainable match results that help companies decide which tenders to pursue.
- Project documentation: requirement specification, UML diagrams, test report and user guide.

## 2. System Requirements

### 2.1 Functional Requirements

| ID | Requirement |
| --- | --- |
| FR-1 | Users can register, log in and log out securely. |
| FR-2 | A company can create and update its profile: business domains, past projects, financial information, licences and certifications. |
| FR-3 | Users can search and filter tenders by keyword, domain, procurement method, organisation and closing date. |
| FR-4 | The system shows tender details, including portal category and ML-suggested domain, clearly labelled. |
| FR-5 | The administrator can import the existing e-GP tender dataset without creating duplicate tenders. |
| FR-6 | The administrator can upload a tender PDF and attach it to a tender ID. |
| FR-7 | The system extracts text from uploaded PDFs and proposes eligibility requirements with the source page. |
| FR-8 | The administrator can approve, edit or reject proposed requirements. |
| FR-9 | The system compares company data with approved requirements and shows Relevant, Possibly Relevant or Not Eligible, with reasons. |

### 2.2 Non-functional Requirements

- **Security:** passwords stored only as secure hashes; each company can access only its own data.
- **Usability:** a simple, responsive dashboard that new users can use without training.
- **Reliability:** original tender data is preserved and never changed during import.
- **Performance:** tender search results appear within a few seconds.
- **Transparency:** every match result explains its reasons and states that it is preliminary.
- **Maintainability:** modular code, version control with GitHub and documented setup.

### 2.3 Hardware and Software Requirements

- **Hardware:** a laptop or desktop with at least 8 GB RAM for development and demonstration.
- **Software:** Windows, macOS or Linux; Docker; a modern web browser; Git.

## 3. Tools & Technologies

| Category | Tools / Technologies |
| --- | --- |
| Frontend | React, Vite, TypeScript, Tailwind CSS |
| Backend | Python, FastAPI |
| Database | MySQL 8 |
| Machine Learning | scikit-learn (existing TF-IDF + Linear SVM classification model) \[3\] |
| Document Processing | pdfplumber (PDF text extraction) |
| Version Control & Collaboration | Git, GitHub |
| Deployment (local) | Docker, Docker Compose |
| Design & Documentation | draw.io (UML diagrams), Microsoft Word |

## 4. Timeline / Work Plan

The project will follow an iterative (Agile) approach with five one-week phases. A working part of the system will be reviewed at the end of each week, and development will be completed before the December 2026 submission.

&#91;embedded content: Work plan · five one-week phases, completed by 20 December 2026\]

| Week | Dates (2026) | Tasks | Deliverable |
| --- | --- | --- | --- |
| 1 | 16–22 Nov | Project setup, MySQL database design, import of the existing tender dataset, ML model integration; UI design | Database with tender data; domain classification working |
| 2 | 23–29 Nov | Login and registration, company profile module, tender search API; profile and login pages | Companies can register and build profiles |
| 3 | 30 Nov–6 Dec | Tender search and detail pages; admin PDF upload and text extraction; collection of sample tender PDFs | Tender discovery and document upload working |
| 4 | 7–13 Dec | Requirement extraction and admin review; matching module; match result pages | Complete flow: upload → review → match |
| 5 | 14–20 Dec | Testing, bug fixing, documentation, final report and presentation | Final system and report ready for submission |

### 4.1 Team Responsibilities

| Member | Role | Responsibilities |
| --- | --- | --- |
| Member 1 (\[Student ID\]) | Backend, Database & ML | MySQL database, data import, ML model integration, FastAPI backend, PDF text and requirement extraction, matching logic |
| Member 2 (\[Student ID\]) | Frontend, UI/UX & Testing | UI design, React frontend pages (profile, search, admin review, match results), sample PDF collection, testing and user guide |
| Both | Shared | Requirement analysis, UML diagrams, code review, final report and presentation |

## 5. Conclusion

TenderIQ Bangladesh aims to make government tender discovery and eligibility checking faster and clearer for companies in Bangladesh. The project builds on the team's completed e-GP data collection and ML classification work and turns it into a practical web platform using React, FastAPI, Python and MySQL 8. The MVP focuses on company profiles, tender discovery, document upload, reviewed requirement extraction and preliminary matching for IT Services and Software tenders. It will be completed by a two-member team within the December 2026 deadline. Advanced features such as OCR, AI-assisted extraction and cloud deployment are planned as future work.

## References

&#91;1\] Bangladesh e-Government Procurement (e-GP) Portal. Available: https://www.eprocure.gov.bd

&#91;2\] Bangladesh Public Procurement Authority (BPPA). Available: https://bppa.gov.bd

&#91;3\] F. Pedregosa et al., "Scikit-learn: Machine Learning in Python," *Journal of Machine Learning Research*, vol. 12, pp. 2825–2830, 2011.

&#91;4\] FastAPI Documentation. Available: https://fastapi.tiangolo.com

&#91;5\] React Documentation. Available: https://react.dev

&#91;6\] MySQL 8.4 Reference Manual. Available: https://dev.mysql.com/doc/refman/8.4/en/
