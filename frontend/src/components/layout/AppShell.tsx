import { ChevronDown, LogOut, Menu, Settings, ShieldCheck, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { ChatWidget } from "@/components/chat/ChatWidget";
import { cn } from "@/lib/utils";
import { paths } from "@/routes/paths";
import type { UserRole } from "@/types/auth";
import { DemoBanner } from "./DemoBanner";
import { Logo } from "./Logo";
import { NAVIGATION } from "./navigation";

function SidebarNav({ role, onNavigate }: { role: UserRole; onNavigate?: () => void }) {
  return (
    <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-5" aria-label="Main navigation">
      {NAVIGATION[role].map((group) => (
        <div key={group.title}>
          <p className="px-3 pb-2 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-emerald-100/45">{group.title}</p>
          <ul className="space-y-0.5">
            {group.items.map((item) => (
              <li key={item.to}>
                <NavLink
                  to={item.to}
                  end={item.end}
                  onClick={onNavigate}
                  className={({ isActive }) =>
                    cn(
                      "group flex items-center gap-3 rounded-md px-3 py-2 text-[13.5px] font-medium transition-colors",
                      isActive ? "bg-white/10 text-white shadow-[inset_2px_0_0_0_#34d399]" : "text-emerald-50/70 hover:bg-white/5 hover:text-white",
                    )
                  }
                >
                  <item.icon className="size-4 shrink-0 opacity-90" aria-hidden />
                  {item.label}
                </NavLink>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </nav>
  );
}

function SidebarFooter({ role }: { role: UserRole }) {
  return (
    <div className="border-t border-white/10 px-5 py-4 text-[11.5px] leading-relaxed text-emerald-50/55">
      {role === "admin" ? (
        <p className="flex items-center gap-1.5">
          <ShieldCheck className="size-3.5" aria-hidden /> Administrator workspace
        </p>
      ) : (
        <p>Preliminary results only. TenderIQ does not submit bids to e-GP.</p>
      )}
    </div>
  );
}

function UserMenu() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDoc = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", onDoc);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDoc);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  if (!user) return null;
  const isAdmin = user.role === "admin";
  const initials = user.email.slice(0, 2).toUpperCase();

  const signOut = async () => {
    setOpen(false);
    await logout();
    navigate(isAdmin ? paths.adminLogin : paths.login, { replace: true });
  };

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={`Account menu for ${user.email}`}
        className="flex items-center gap-2 rounded-lg py-1 pl-1 pr-2 hover:bg-sage-100"
      >
        <span className="flex size-8 items-center justify-center rounded-full bg-forest-800 text-xs font-semibold text-white">{initials}</span>
        <span className="hidden text-left leading-tight md:block">
          <span className="block max-w-48 truncate text-[13px] font-medium">{user.email}</span>
          <span className="block text-[11px] text-muted-foreground">{isAdmin ? "Administrator" : "Company user"}</span>
        </span>
        <ChevronDown className="size-4 text-muted-foreground" aria-hidden />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 z-40 mt-2 w-56 animate-slide-up rounded-lg border bg-card p-1 shadow-pop">
          <div className="border-b px-3 py-2 md:hidden">
            <p className="truncate text-[13px] font-medium">{user.email}</p>
            <p className="text-[11px] text-muted-foreground">{isAdmin ? "Administrator" : "Company user"}</p>
          </div>
          <Link
            role="menuitem"
            to={isAdmin ? paths.admin.settings : paths.company.settings}
            onClick={() => setOpen(false)}
            className="flex items-center gap-2 rounded-md px-3 py-2 text-[13px] hover:bg-sage-50"
          >
            <Settings className="size-4" aria-hidden /> Settings
          </Link>
          <button role="menuitem" type="button" onClick={signOut} className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-left text-[13px] text-red-700 hover:bg-red-50">
            <LogOut className="size-4" aria-hidden /> Sign out
          </button>
        </div>
      )}
    </div>
  );
}

export function AppShell({ role }: { role: UserRole }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();

  useEffect(() => setMobileOpen(false), [location.pathname]);
  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [location.pathname]);

  return (
    <div className="min-h-screen bg-background">
      <div data-print="hide">
        <DemoBanner />
      </div>
      <div className="flex">
        <aside data-print="hide" className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col bg-forest-900 lg:flex">
          <div className="flex h-16 items-center border-b border-white/10 px-5">
            <Link to={role === "admin" ? paths.admin.dashboard : paths.company.dashboard} aria-label="TenderIQ home">
              <Logo inverted />
            </Link>
          </div>
          <SidebarNav role={role} />
          <SidebarFooter role={role} />
        </aside>

        {mobileOpen && (
          <div className="fixed inset-0 z-40 lg:hidden">
            <div className="absolute inset-0 animate-fade-in bg-forest-950/50" onClick={() => setMobileOpen(false)} aria-hidden />
            <aside className="relative flex h-full w-72 max-w-[85vw] animate-slide-up flex-col bg-forest-900">
              <div className="flex h-16 items-center justify-between border-b border-white/10 px-5">
                <Logo inverted />
                <button type="button" onClick={() => setMobileOpen(false)} className="rounded-md p-1.5 text-white/80 hover:bg-white/10" aria-label="Close menu">
                  <X className="size-5" />
                </button>
              </div>
              <SidebarNav role={role} onNavigate={() => setMobileOpen(false)} />
              <SidebarFooter role={role} />
            </aside>
          </div>
        )}

        <div className="flex min-w-0 flex-1 flex-col">
          <header data-print="hide" className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b bg-card/90 px-4 backdrop-blur sm:px-6">
            <div className="flex items-center gap-2">
              <button type="button" onClick={() => setMobileOpen(true)} className="rounded-md p-2 hover:bg-sage-100 lg:hidden" aria-label="Open menu">
                <Menu className="size-5" />
              </button>
              <div className="lg:hidden">
                <Logo />
              </div>
              <p className="hidden text-[13px] text-muted-foreground lg:block">
                {role === "admin" ? "Admin Dashboard · tender data and requirement review" : "Company Dashboard · tender discovery and preliminary eligibility"}
              </p>
            </div>
            <UserMenu />
          </header>
          <main className="mx-auto w-full max-w-7xl flex-1 animate-fade-in px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
            <Outlet />
          </main>
        </div>
      </div>
      <div data-print="hide">
        <ChatWidget role={role} />
      </div>
    </div>
  );
}
