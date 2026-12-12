from . import admin, auth, awards, chat, company, eligibility, health, ml, tenders, tracking

ALL_ROUTERS = [health.router, auth.router, tenders.router, eligibility.router, tracking.router, tracking.checklist_router, company.router, admin.router, ml.router, chat.router, awards.router]
