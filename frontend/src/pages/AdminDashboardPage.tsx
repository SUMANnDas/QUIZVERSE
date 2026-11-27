import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Activity, AlertTriangle, CheckCircle2, Database, Users } from "lucide-react";
import { DashboardLayout } from "../layouts/DashboardLayout";
import { apiRequest } from "../services/api";

interface AdminAnalytics {
  total_users: number;
  active_examinations: number;
  completed_assessments: number;
  average_score: number;
  total_questions: number;
  pending_question_reviews: number;
  total_proctoring_events: number;
  high_risk_sessions: number;
  category_popularity: { name: string; count: number }[];
  score_distribution: { range: string; count: number }[];
  violation_statistics: { type: string; count: number }[];
}

export function AdminDashboardPage() {
  const { data } = useQuery({
    queryKey: ["admin-analytics"],
    queryFn: () => apiRequest<AdminAnalytics>("/admin/analytics"),
    refetchInterval: 20000,
  });

  return (
    <DashboardLayout variant="admin">
      <div className="space-y-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-xl font-bold text-slate-900">Administrator Operations Overview</h1>
            <p className="text-sm text-slate-600">Platform telemetry, question governance, and examination integrity metrics.</p>
          </div>
          <Link
            to="/admin/proctoring"
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
          >
            <Activity className="h-3.5 w-3.5" />
            Open Live Proctoring Feed
          </Link>
        </div>

        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {[
            { label: "Total Registered Users", value: data?.total_users ?? 0, icon: Users },
            { label: "Active Examinations", value: data?.active_examinations ?? 0, icon: Activity },
            { label: "Completed Assessments", value: `${data?.completed_assessments ?? 0} (${data?.average_score ?? 0}% avg)`, icon: CheckCircle2 },
            { label: "High-Risk Proctoring", value: `${data?.high_risk_sessions ?? 0} (${data?.total_proctoring_events ?? 0} events)`, icon: AlertTriangle },
          ].map((k) => {
            const Icon = k.icon;
            return (
              <div key={k.label} className="rounded-xl border border-slate-200 bg-white p-4">
                <div className="flex items-center justify-between text-slate-500">
                  <span className="text-xs font-medium">{k.label}</span>
                  <Icon className="h-4 w-4 text-blue-700" />
                </div>
                <p className="mt-2 font-mono text-xl font-bold text-slate-900">{k.value}</p>
              </div>
            );
          })}
        </div>

        {Boolean(data?.pending_question_reviews) && (
          <div className="flex items-center justify-between rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
            <div className="flex items-center gap-2">
              <Database className="h-4 w-4 text-amber-700" />
              <span><strong>{data?.pending_question_reviews}</strong> imported or generated question(s) await validation before entering exams.</span>
            </div>
            <Link to="/admin/questions" className="text-xs font-semibold text-amber-900 underline">
              Review Queue
            </Link>
          </div>
        )}

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="text-sm font-semibold text-slate-900">Score Distribution</h2>
            <div className="mt-4 h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data?.score_distribution || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="range" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="text-sm font-semibold text-slate-900">Category Popularity</h2>
            <div className="mt-4 h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data?.category_popularity || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#059669" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="text-sm font-semibold text-slate-900">Proctoring Incident Types</h2>
            <div className="mt-4 h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data?.violation_statistics || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="type" tick={{ fontSize: 9 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#d97706" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
