import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { Bell, LogOut, Menu, ShieldCheck, User as UserIcon, X } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../services/api";
import { QuizverseLogo } from "./QuizverseLogo";

interface NotificationItem {
  id: string;
  title: string;
  message: string;
  is_read: boolean;
  link?: string | null;
  created_at: string;
}

export function Navbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);

  const { data: notifData } = useQuery({
    queryKey: ["notifications"],
    queryFn: () => apiRequest<{ items: NotificationItem[]; unread_count: number }>("/notifications/"),
    enabled: Boolean(user),
    refetchInterval: 30000,
  });

  const markAllMut = useMutation({
    mutationFn: () => apiRequest("/notifications/read-all", { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["notifications"] }),
  });

  const handleLogout = async () => {
    await logout();
    navigate("/");
  };

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur-sm">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
        <Link to="/" className="focus:outline-none">
          <QuizverseLogo />
        </Link>

        <nav className="hidden md:flex items-center gap-6 text-sm font-medium text-slate-600">
          {!user ? (
            <>
              <a href="/#categories" className="hover:text-slate-900 transition-colors">Assessments</a>
              <a href="/#how-it-works" className="hover:text-slate-900 transition-colors">Methodology</a>
              <a href="/#security" className="hover:text-slate-900 transition-colors">Proctoring & Security</a>
              <a href="/#faq" className="hover:text-slate-900 transition-colors">FAQ</a>
            </>
          ) : (
            <>
              <Link to="/dashboard" className="hover:text-slate-900 transition-colors">Dashboard</Link>
              <Link to="/assessments" className="hover:text-slate-900 transition-colors">Assessments</Link>
              <Link to="/history" className="hover:text-slate-900 transition-colors">History</Link>
              {user.role === "admin" && (
                <Link
                  to="/admin"
                  className="inline-flex items-center gap-1.5 rounded-md bg-slate-100 px-2.5 py-1 text-slate-800 hover:bg-slate-200 transition-colors"
                >
                  <ShieldCheck className="h-3.5 w-3.5 text-blue-700" />
                  Admin Console
                </Link>
              )}
            </>
          )}
        </nav>

        <div className="hidden md:flex items-center gap-3">
          {!user ? (
            <>
              <Link
                to="/login"
                className="rounded-lg px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100 transition-colors"
              >
                Sign in
              </Link>
              <Link
                to="/register"
                className="rounded-lg bg-blue-700 px-4 py-2 text-sm font-medium text-white hover:bg-blue-800 transition-colors shadow-sm"
              >
                Get Started
              </Link>
            </>
          ) : (
            <div className="flex items-center gap-2.5">
              <div className="relative">
                <button
                  type="button"
                  aria-label="Notifications"
                  onClick={() => setNotifOpen((o) => !o)}
                  className="relative rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50"
                >
                  <Bell className="h-4 w-4" />
                  {(notifData?.unread_count || 0) > 0 && (
                    <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-blue-700 text-[10px] font-semibold text-white">
                      {notifData?.unread_count}
                    </span>
                  )}
                </button>
                {notifOpen && (
                  <div className="absolute right-0 mt-2 w-80 rounded-xl border border-slate-200 bg-white p-3 shadow-lg">
                    <div className="flex items-center justify-between pb-2 border-b border-slate-100">
                      <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">Notifications</span>
                      <button
                        type="button"
                        onClick={() => markAllMut.mutate()}
                        className="text-xs font-medium text-blue-700 hover:underline"
                      >
                        Mark all read
                      </button>
                    </div>
                    <div className="mt-2 max-h-64 overflow-y-auto divide-y divide-slate-100">
                      {(notifData?.items || []).length === 0 ? (
                        <p className="py-4 text-center text-xs text-slate-500">No notifications yet.</p>
                      ) : (
                        notifData?.items.map((n) => (
                          <div
                            key={n.id}
                            onClick={() => {
                              setNotifOpen(false);
                              if (n.link) navigate(n.link);
                            }}
                            className={`cursor-pointer py-2.5 px-2 rounded-md hover:bg-slate-50 ${!n.is_read ? "bg-blue-50/40" : ""}`}
                          >
                            <p className="text-xs font-semibold text-slate-800">{n.title}</p>
                            <p className="text-xs text-slate-600 mt-0.5">{n.message}</p>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                )}
              </div>

              <Link
                to="/profile"
                className="inline-flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                <UserIcon className="h-4 w-4 text-slate-500" />
                <span className="max-w-[130px] truncate">{user.full_name}</span>
              </Link>
              <button
                type="button"
                onClick={handleLogout}
                title="Sign out"
                className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50 hover:text-rose-600"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </div>
          )}
        </div>

        <button
          type="button"
          className="md:hidden rounded-lg p-2 text-slate-600 hover:bg-slate-100"
          onClick={() => setMobileOpen((v) => !v)}
          aria-label="Toggle navigation"
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {mobileOpen && (
        <div className="md:hidden border-t border-slate-200 bg-white px-4 py-3 space-y-2 text-sm">
          {!user ? (
            <>
              <Link to="/login" onClick={() => setMobileOpen(false)} className="block py-2 font-medium text-slate-700">Sign in</Link>
              <Link to="/register" onClick={() => setMobileOpen(false)} className="block rounded-lg bg-blue-700 px-3 py-2 text-center font-medium text-white">
                Create Account
              </Link>
            </>
          ) : (
            <>
              <Link to="/dashboard" onClick={() => setMobileOpen(false)} className="block py-1.5 font-medium text-slate-700">Dashboard</Link>
              <Link to="/assessments" onClick={() => setMobileOpen(false)} className="block py-1.5 font-medium text-slate-700">Assessments</Link>
              <Link to="/history" onClick={() => setMobileOpen(false)} className="block py-1.5 font-medium text-slate-700">History</Link>
              <Link to="/profile" onClick={() => setMobileOpen(false)} className="block py-1.5 font-medium text-slate-700">Profile</Link>
              {user.role === "admin" && (
                <Link to="/admin" onClick={() => setMobileOpen(false)} className="block py-1.5 font-semibold text-blue-700">Admin Console</Link>
              )}
              <button onClick={handleLogout} className="block w-full text-left py-1.5 font-medium text-rose-600">Sign out</button>
            </>
          )}
        </div>
      )}
    </header>
  );
}
