import React from "react";
import { NavLink } from "react-router-dom";
import {
  Activity,
  BarChart3,
  BookOpen,
  CheckCircle2,
  ClipboardCheck,
  Database,
  History,
  LayoutDashboard,
  Settings,
  ShieldAlert,
  User,
  Users,
} from "lucide-react";
import { Navbar } from "../components/Navbar";
import { useAuth } from "../context/AuthContext";

interface DashboardLayoutProps {
  children: React.ReactNode;
  variant?: "user" | "admin";
}

export function DashboardLayout({ children, variant = "user" }: DashboardLayoutProps) {
  const { user } = useAuth();

  const userLinks = [
    { to: "/dashboard", label: "Overview", icon: LayoutDashboard, section: "Workspace" },
    { to: "/assessments", label: "Assessment Catalog", icon: BookOpen, section: "Workspace" },
    { to: "/configure-exam", label: "Custom Exam Builder", icon: ClipboardCheck, section: "Workspace" },
    { to: "/history", label: "Results & History", icon: History, section: "Records" },
    { to: "/profile", label: "Profile & Sessions", icon: User, section: "Records" },
  ];

  const adminLinks = [
    { to: "/admin", label: "Operations Analytics", icon: BarChart3, end: true, section: "Administration" },
    { to: "/admin/questions", label: "Question Bank", icon: Database, section: "Administration" },
    { to: "/admin/assessments", label: "Exam Templates", icon: ClipboardCheck, section: "Administration" },
    { to: "/admin/users", label: "User Directory", icon: Users, section: "Administration" },
    { to: "/admin/proctoring", label: "Live Proctoring", icon: ShieldAlert, section: "Operations" },
    { to: "/admin/settings", label: "Settings & Audit", icon: Settings, section: "Operations" },
    { to: "/dashboard", label: "Learner View", icon: Activity, section: "Switch" },
  ];

  const links = variant === "admin" ? adminLinks : userLinks;
  const initials = (user?.full_name || "Q")
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase())
    .join("");

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <Navbar />

      {/* Compact Horizontal Workspace Nav for Mobile/Tablet */}
      <div className="lg:hidden border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center gap-1.5 overflow-x-auto px-4 py-2 sm:px-6">
          {links.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={"end" in item ? Boolean(item.end) : false}
                className={({ isActive }) =>
                  `inline-flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                    isActive
                      ? "bg-slate-900 text-white"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`
                }
              >
                <Icon className="h-3.5 w-3.5" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </div>
      </div>

      <div className="mx-auto flex w-full max-w-7xl flex-1 gap-6 px-4 py-6 sm:px-6 lg:px-8">
        <aside className="hidden lg:block w-60 shrink-0">
          <div className="sticky top-24 flex flex-col gap-3">
            <div className="rounded-xl border border-slate-200 bg-white p-3 space-y-1">
              <p className="px-3 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                {variant === "admin" ? "Admin Console" : "Assessment Suite"}
              </p>
              {links.map((item, idx) => {
                const Icon = item.icon;
                const prevSection = idx > 0 ? links[idx - 1].section : item.section;
                const showDivider = idx > 0 && item.section !== prevSection;
                return (
                  <React.Fragment key={item.to}>
                    {showDivider && (
                      <p className="px-3 pt-3 pb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400 border-t border-slate-100 mt-2">
                        {item.section}
                      </p>
                    )}
                    <NavLink
                      to={item.to}
                      end={"end" in item ? Boolean(item.end) : false}
                      className={({ isActive }) =>
                        `group flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                          isActive
                            ? "bg-blue-50/90 text-blue-800 border-l-2 border-blue-700"
                            : "text-slate-600 hover:bg-slate-50 hover:text-slate-900 border-l-2 border-transparent"
                        }`
                      }
                    >
                      <Icon className="h-4 w-4 shrink-0" />
                      <span className="truncate">{item.label}</span>
                    </NavLink>
                  </React.Fragment>
                );
              })}
            </div>

            {user && (
              <div className="rounded-xl border border-slate-200 bg-white p-3.5">
                <div className="flex items-center gap-3">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-900 text-xs font-semibold text-white">
                    {initials || "Q"}
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-xs font-semibold text-slate-900">{user.full_name}</p>
                    <p className="truncate text-[11px] text-slate-500">{user.email}</p>
                  </div>
                </div>
                <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-2.5 text-[11px]">
                  <span className="inline-flex items-center gap-1 font-medium text-emerald-700">
                    <CheckCircle2 className="h-3 w-3" />
                    {user.email_verified ? "Verified" : "Pending"}
                  </span>
                  <span className="rounded bg-slate-100 px-1.5 py-0.5 font-medium capitalize text-slate-600">
                    {user.role}
                  </span>
                </div>
              </div>
            )}
          </div>
        </aside>
        <main className="min-w-0 flex-1">{children}</main>
      </div>
    </div>
  );
}
