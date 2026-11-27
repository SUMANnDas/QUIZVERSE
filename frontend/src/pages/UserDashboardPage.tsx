import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ArrowRight, Award, Brain, CheckCircle2, Compass, PlayCircle, TrendingUp } from "lucide-react";
import { DashboardLayout } from "../layouts/DashboardLayout";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../services/api";
import type { PersonalityProfile } from "../types";

interface DashboardAnalytics {
  total_assessments_completed: number;
  total_knowledge_exams: number;
  total_personality_profiles: number;
  average_score: number;
  best_score: number;
  active_session_id?: string | null;
  score_trend: { date: string; title: string; accuracy: number; weighted: number }[];
  category_mastery: { category: string; accuracy: number; attempts: number }[];
  recent_history: {
    session_id: string;
    title: string;
    category: string;
    accuracy_pct: number;
    weighted_score_pct: number;
    review_status: string;
    submitted_at: string;
  }[];
  personality_profiles: PersonalityProfile[];
  achievements: { id: string; title: string; description: string }[];
  recommendations: {
    title: string;
    reason: string;
    category: string;
    subcategory?: string;
    personality_type?: string;
    exam_mode?: string;
  }[];
}

export function UserDashboardPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState<"knowledge" | "personality">("knowledge");

  const { data, isLoading } = useQuery({
    queryKey: ["user-dashboard"],
    queryFn: () => apiRequest<DashboardAnalytics>("/analytics/dashboard"),
  });

  const latestProfile = data?.personality_profiles?.[0];

  return (
    <DashboardLayout>
      <div className="space-y-6">
        {/* Welcome Banner */}
        <div className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-6 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-xl font-bold text-slate-900">Welcome back, {user?.full_name}</h1>
            <p className="mt-1 text-sm text-slate-600">
              Track cognitive progression, inspect category mastery, or launch a calibrated assessment.
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5">
            {data?.active_session_id && (
              <button
                type="button"
                onClick={() => navigate(`/exam/${data.active_session_id}`)}
                className="inline-flex items-center gap-2 rounded-lg border border-amber-300 bg-amber-50 px-4 py-2 text-sm font-semibold text-amber-900 hover:bg-amber-100"
              >
                <PlayCircle className="h-4 w-4" />
                Resume Active Exam
              </button>
            )}
            <Link
              to="/assessments"
              className="inline-flex items-center gap-2 rounded-lg bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800"
            >
              Start New Assessment
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>

        {/* KPI Cards */}
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {[
            { label: "Assessments Completed", value: data?.total_assessments_completed ?? 0, icon: CheckCircle2 },
            { label: "Average Accuracy", value: `${data?.average_score ?? 0}%`, icon: TrendingUp },
            { label: "Best Exam Score", value: `${data?.best_score ?? 0}%`, icon: Award },
            { label: "Personality Profiles", value: data?.total_personality_profiles ?? 0, icon: Compass },
          ].map((kpi) => {
            const Icon = kpi.icon;
            return (
              <div key={kpi.label} className="rounded-xl border border-slate-200 bg-white p-4">
                <div className="flex items-center justify-between text-slate-400">
                  <span className="text-xs font-medium text-slate-500">{kpi.label}</span>
                  <Icon className="h-4 w-4 text-blue-700" />
                </div>
                <p className="mt-2 font-mono text-2xl font-bold text-slate-900 tabular-nums">{kpi.value}</p>
              </div>
            );
          })}
        </div>

        {/* Dedicated Switcher: Knowledge/IQ Dashboard vs Personality Dashboard */}
        <div className="flex items-center gap-2 border-b border-slate-200 pb-2">
          <button
            type="button"
            onClick={() => setActiveTab("knowledge")}
            className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-semibold transition-colors ${
              activeTab === "knowledge" ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            <Brain className="h-4 w-4" />
            Knowledge &amp; IQ Analytics
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("personality")}
            className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-semibold transition-colors ${
              activeTab === "personality" ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            <Compass className="h-4 w-4" />
            Personality Profile
          </button>
        </div>

        {isLoading ? (
          <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
            Loading dashboard analytics...
          </div>
        ) : activeTab === "knowledge" ? (
          <div className="space-y-6">
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <div className="rounded-xl border border-slate-200 bg-white p-5">
                <h2 className="text-sm font-semibold text-slate-900">Performance Score Trend</h2>
                <p className="text-xs text-slate-500">Accuracy &amp; difficulty-weighted score across recent exams</p>
                <div className="mt-4 h-64">
                  {(data?.score_trend || []).length === 0 ? (
                    <div className="flex h-full items-center justify-center text-xs text-slate-400">
                      Complete your first Knowledge or IQ examination to unlock trend visualizations.
                    </div>
                  ) : (
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={data?.score_trend}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#64748b" }} />
                        <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "#64748b" }} />
                        <Tooltip />
                        <Area type="monotone" dataKey="accuracy" name="Accuracy %" stroke="#1d4ed8" fill="#dbeafe" strokeWidth={2} />
                        <Area type="monotone" dataKey="weighted" name="Weighted %" stroke="#059669" fill="#d1fae5" strokeWidth={2} />
                      </AreaChart>
                    </ResponsiveContainer>
                  )}
                </div>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-5">
                <h2 className="text-sm font-semibold text-slate-900">Topic Mastery</h2>
                <p className="text-xs text-slate-500">Accuracy percentage across attempted subcategories</p>
                <div className="mt-4 h-64">
                  {(data?.category_mastery || []).length === 0 ? (
                    <div className="flex h-full items-center justify-center text-xs text-slate-400">
                      Topic mastery metrics will appear after completing assessments.
                    </div>
                  ) : (
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={data?.category_mastery} layout="vertical" margin={{ left: 30 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 11, fill: "#64748b" }} />
                        <YAxis dataKey="category" type="category" width={115} tick={{ fontSize: 11, fill: "#334155" }} />
                        <Tooltip />
                        <Bar dataKey="accuracy" name="Accuracy %" fill="#2563eb" radius={[0, 4, 4, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  )}
                </div>
              </div>
            </div>

            {/* Recent Exams + Recommendations + Achievements */}
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
              <div className="lg:col-span-2 rounded-xl border border-slate-200 bg-white p-5">
                <div className="flex items-center justify-between mb-3">
                  <h2 className="text-sm font-semibold text-slate-900">Recent Examination History</h2>
                  <Link to="/history" className="text-xs font-medium text-blue-700 hover:underline">View all</Link>
                </div>
                {(data?.recent_history || []).length === 0 ? (
                  <p className="py-8 text-center text-xs text-slate-400">No completed examinations yet.</p>
                ) : (
                  <div className="divide-y divide-slate-100">
                    {data?.recent_history.map((item) => (
                      <div key={item.session_id} className="flex items-center justify-between py-3 text-sm">
                        <div>
                          <Link to={`/results/${item.session_id}`} className="font-medium text-slate-900 hover:text-blue-700">
                            {item.title}
                          </Link>
                          <p className="text-xs text-slate-500 capitalize">
                            {item.category.replace(/_/g, " ")} · {new Date(item.submitted_at).toLocaleDateString()}
                          </p>
                        </div>
                        <div className="text-right">
                          <span className="font-mono font-semibold text-slate-900">{item.accuracy_pct}%</span>
                          <p className="text-[11px] capitalize text-slate-500">{item.review_status}</p>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="space-y-4">
                <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
                  <h2 className="text-sm font-semibold text-slate-900">Recommended Next Steps</h2>
                  {(data?.recommendations || []).map((rec) => (
                    <div key={rec.title} className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                      <p className="text-xs font-semibold text-slate-900">{rec.title}</p>
                      <p className="mt-1 text-xs text-slate-600">{rec.reason}</p>
                      <button
                        type="button"
                        onClick={() =>
                          rec.category === "personality"
                            ? navigate("/assessments")
                            : navigate("/configure-exam", { state: rec })
                        }
                        className="mt-2 text-xs font-semibold text-blue-700 hover:underline"
                      >
                        Launch &rarr;
                      </button>
                    </div>
                  ))}
                </div>

                <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-2.5">
                  <h2 className="text-sm font-semibold text-slate-900">Achievements</h2>
                  {(data?.achievements || []).length === 0 ? (
                    <p className="text-xs text-slate-400">Complete assessments to earn milestone badges.</p>
                  ) : (
                    data?.achievements.map((a) => (
                      <div key={a.id} className="flex items-start gap-2.5 rounded-lg bg-emerald-50/60 border border-emerald-200 p-2.5">
                        <Award className="h-4 w-4 text-emerald-700 mt-0.5 shrink-0" />
                        <div>
                          <p className="text-xs font-semibold text-emerald-900">{a.title}</p>
                          <p className="text-[11px] text-emerald-800">{a.description}</p>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          </div>
        ) : (
          <div className="rounded-xl border border-slate-200 bg-white p-6">
            {!latestProfile ? (
              <div className="py-10 text-center space-y-3">
                <Compass className="mx-auto h-9 w-9 text-slate-400" />
                <h2 className="text-base font-semibold text-slate-900">No Personality Profile Yet</h2>
                <p className="mx-auto max-w-md text-sm text-slate-600">
                  Complete one of the 8 self-reflection inventories (Big Five, Leadership, Work Style, Emotional Intelligence)
                  to visualize your normalized 0–100 trait radar.
                </p>
                <Link
                  to="/assessments"
                  className="inline-block rounded-lg bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800"
                >
                  Choose a Personality Assessment
                </Link>
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-8 lg:grid-cols-12 items-center">
                <div className="lg:col-span-6 h-72">
                  <ResponsiveContainer width="100%" height="100%">
                    <RadarChart data={latestProfile.trait_scores}>
                      <PolarGrid stroke="#cbd5e1" />
                      <PolarAngleAxis dataKey="trait" tick={{ fontSize: 11, fill: "#334155" }} />
                      <PolarRadiusAxis domain={[0, 100]} tick={{ fontSize: 10 }} />
                      <Radar name={latestProfile.title} dataKey="score" stroke="#1d4ed8" fill="#3b82f6" fillOpacity={0.28} />
                      <Tooltip />
                    </RadarChart>
                  </ResponsiveContainer>
                </div>
                <div className="lg:col-span-6 space-y-4">
                  <div>
                    <span className="text-xs font-semibold uppercase tracking-wider text-blue-700">Latest Profile</span>
                    <h2 className="text-lg font-bold text-slate-900">{latestProfile.title}</h2>
                    <p className="mt-1.5 text-sm text-slate-600">{latestProfile.overall_summary}</p>
                  </div>
                  <div className="space-y-2">
                    {latestProfile.trait_scores.map((t) => (
                      <div key={t.trait} className="space-y-1">
                        <div className="flex justify-between text-xs font-medium">
                          <span className="text-slate-700">{t.trait}</span>
                          <span className="font-mono text-slate-900">{t.score}/100 ({t.band})</span>
                        </div>
                        <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                          <div className="h-full bg-blue-600 rounded-full" style={{ width: `${t.score}%` }} />
                        </div>
                      </div>
                    ))}
                  </div>
                  <div className="flex flex-wrap gap-3 pt-2">
                    <Link
                      to={`/personality/report/${latestProfile.session_id}`}
                      className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
                    >
                      Open Full Report &amp; PDF
                    </Link>
                    <Link
                      to="/assessments"
                      className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                    >
                      Take Another Inventory
                    </Link>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </DashboardLayout>
  );
}
