/**
 * Service registry. UI code imports services from here only.
 * VITE_USE_MOCK_API=true  → demo implementations (src/mocks), browser-only demo data.
 * VITE_USE_MOCK_API=false → FastAPI implementations (src/services/api) via Axios.
 */
import { env } from "@/config/env";
import {
  mockAdminService,
  mockAuthService,
  mockAwardService,
  mockChatService,
  mockCompanyService,
  mockMatchService,
  mockTenderService,
  mockTrackingService,
} from "@/mocks/services";
import { apiAdminService, apiAuthService, apiAwardService, apiChatService, apiCompanyService, apiMatchService, apiTenderService, apiTrackingService } from "./api";
import type { AdminService, AuthService, AwardService, ChatService, CompanyService, MatchService, TenderService, TrackingService } from "./contracts";

const demo = env.useMockApi;

export const authService: AuthService = demo ? mockAuthService : apiAuthService;
export const tenderService: TenderService = demo ? mockTenderService : apiTenderService;
export const matchService: MatchService = demo ? mockMatchService : apiMatchService;
export const trackingService: TrackingService = demo ? mockTrackingService : apiTrackingService;
export const companyService: CompanyService = demo ? mockCompanyService : apiCompanyService;
export const adminService: AdminService = demo ? mockAdminService : apiAdminService;

export const awardService: AwardService = demo ? mockAwardService : apiAwardService;
export const chatService: ChatService = demo ? mockChatService : apiChatService;

export const isDemoMode = demo;
