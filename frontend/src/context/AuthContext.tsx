import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { authService } from "@/services";
import { UNAUTHORIZED_EVENT } from "@/services/http";
import type { LoginRequest, RegisterRequest, User, UserRole } from "@/types/auth";

interface AuthContextValue {
  user: User | null;
  initializing: boolean;
  login: (req: LoginRequest, role: UserRole) => Promise<User>;
  register: (req: RegisterRequest) => Promise<User>;
  /** Confirm the e-mail code; updates the signed-in user. */
  verifyEmail: (code: string) => Promise<User>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [initializing, setInitializing] = useState(true);

  useEffect(() => {
    let cancelled = false;
    authService
      .me()
      .then((u) => !cancelled && setUser(u))
      .catch(() => !cancelled && setUser(null))
      .finally(() => !cancelled && setInitializing(false));
    const onUnauthorized = () => setUser(null);
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    return () => {
      cancelled = true;
      window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    };
  }, []);

  const login = useCallback(async (req: LoginRequest, role: UserRole) => {
    const u = await authService.login(req, role);
    setUser(u);
    return u;
  }, []);

  const register = useCallback(async (req: RegisterRequest) => {
    const u = await authService.register(req);
    setUser(u);
    return u;
  }, []);

  const verifyEmail = useCallback(async (code: string) => {
    const u = await authService.verifyEmail(code);
    setUser(u);
    return u;
  }, []);

  const logout = useCallback(async () => {
    try {
      await authService.logout();
    } finally {
      setUser(null);
    }
  }, []);

  const value = useMemo(() => ({ user, initializing, login, register, verifyEmail, logout }), [user, initializing, login, register, verifyEmail, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
