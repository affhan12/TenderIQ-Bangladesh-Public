export type UserRole = "company_user" | "admin";

export interface User {
  id: string;
  email: string;
  role: UserRole;
  companyId: string | null;
  isActive: boolean;
  createdAt: string;
  /** False until a company user confirms the e-mail code (absent = verified). */
  emailVerified?: boolean;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  legalName: string;
  companyType: string;
  district: string;
  email: string;
  password: string;
}

export interface ChangePasswordRequest {
  currentPassword: string;
  newPassword: string;
}
