import React from "react";
import { NavLink } from "react-router-dom";
import {
  Activity,
  BarChart3,
  BookOpen,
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

interface DashboardLayoutProps {
  children: React.ReactNode;
  variant?: "user" | "admin";
}

export function DashboardLayout({ children, variant = "user" }: DashboardLayoutProps) {
  const userLinks = [
    { to: "/dashboard", label: "Overview", icon: LayoutDashboard },
    { to: "/assessments", label: "Assessments", icon: BookOpen },
    { to: "/configure-exam", label: "Custom Exam", icon: ClipboardCheck },
    { to: "/history", label: "History", icon: History },
    { to: "/profile", label: "Profile & Sessions", icon: User },
  ];

  const adminLinks = [
    { to: "/admin", label: "Analytics", icon: BarChart3, end: true },
    { to: "/admin/questions", label: "Question Bank", icon: Database },
    { to: "/admin/assessments", label: "Assessments", icon: ClipboardCheck },
    { to: "/admin/users", label: "Users", icon: Users },
    { to: "/admin/proctoring", label: "Live Proctoring", icon: ShieldAlert },
    { to: "/admin/settings", label: "Settings & Audit", icon: Settings },
    { to: "/dashboard", label: "Learner View", icon: Activity },
  ];

  const links = variant === "admin" ? adminLinks : userLinks;

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <Navbar />
      <div className="mx-auto flex w-full max-w-7xl flex-1 gap-6 px-4 py-6 sm:px-6 lg:px-8">
        <aside className="hidden lg:block w-56 shrink-0">
          <div className="sticky top-24 rounded-xl border border-slate-200 bg-white p-3 space-y-1">
            <p className="px-3 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              {variant === "admin" ? "Administration" : "Workspace"}
            </p>
            {links.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={"end" in item ? Boolean(item.end) : false}
                  className={({ isActive }) =>
                    `flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                      isActive ? "bg-blue-50 text-blue-800" : "text-slate-600 hover:bg-slate-50 hover:text-slate-900"
                    }`
                  }
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
          </div>
        </aside>
        <main className="min-w-0 flex-1">{children}</main>
      </div>
    </div>
  );
}
