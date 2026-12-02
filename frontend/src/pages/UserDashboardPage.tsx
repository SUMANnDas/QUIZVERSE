import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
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
import {
  ArrowRight,
  Award,
  BookOpen,
  Brain,
  CheckCircle2,
  Clock,
  Compass,
  FileText,
  Gauge,
  LayoutGrid,
  PlayCircle,
  Share2,
  ShieldCheck,
  Sliders,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import { DashboardLayout } from "../layouts/DashboardLayout";
import { ShareExamModal, type SharePrefill } from "../components/ShareExamModal";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { ApiError, apiRequest } from "../services/api";
import type { Assessment, PersonalityProfile, PersonalitySession } from "../types";

interface FeaturedPersonalityCard {
  slug: string;
  title: string;
  description: string;
  dimensions: string[];
  item_count: number;
  completed_count: number;
}

interface DashboardAnalytics {
  total_assessments_completed: number;
  total_knowledge_exams: number;
  total_personality_profiles: number;
  average_score: number;
  best_score: number;
  avg_time_per_question_sec?: number;
  integrity_clean_rate_pct?: number;
  active_session_id?: string | null;
  score_trend: { date: string; title: string; accuracy: number; weighted: number }[];
  category_mastery: { category: string; accuracy: number; attempts: number }[];
  difficulty_breakdown?: { difficulty: string; accuracy: number; attempts: number }[];
  recent_history: {
    session_id: string;
    title: string;
    category: string;
    accuracy_pct: number;
    weighted_score_pct: number;
    review_status: string;
    submitted_at: string;
  }[];
  recent_personality_history?: {
    session_id: string;
    assessment_type: string;
    title: string;
    top_trait?: string | null;
    top_score?: number | null;
    created_at: string;
  }[];
  personality_profiles: PersonalityProfile[];
  featured_exams?: Assessment[];
  featured_personality?: FeaturedPersonalityCard[];
  achievements: { id: string; title: string; description: string }[];
  milestone_progress?: {
    id: string;
    title: string;
    description: string;
    unlocked: boolean;
    progress_label: string;
    progress_pct: number;
  }[];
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
  const { pushToast } = useToast();

  const [activeTab, setActiveTab] = useState<"overview" | "knowledge" | "personality">("overview");
  const [launchFilter, setLaunchFilter] = useState<"all" | "general_knowledge" | "iq_reasoning" | "personality">("all");
  const [masteryView, setMasteryView] = useState<"topic" | "difficulty">("topic");
  const [activityFilter, setActivityFilter] = useState<"all" | "exams" | "personality">("all");
  const [selectedProfileIdx, setSelectedProfileIdx] = useState<number>(0);

  const { data, isLoading } = useQuery({
    queryKey: ["user-dashboard"],
    queryFn: () => apiRequest<DashboardAnalytics>("/analytics/dashboard"),
  });

  const [shareModalOpen, setShareModalOpen] = useState(false);
  const [sharePrefill, setSharePrefill] = useState<SharePrefill | null>(null);

  const startPersonalityMut = useMutation({
    mutationFn: (slug: string) =>
      apiRequest<PersonalitySession>("/personality/start", {
        method: "POST",
        body: JSON.stringify({ assessment_type: slug, scale_points: 7 }),
      }),
    onSuccess: (session) => {
      navigate(`/personality/${session.session_id}`, { state: { session } });
    },
    onError: (err) => {
      pushToast(err instanceof ApiError ? err.message : "Could not start personality inventory", "error");
    },
  });

  const profiles = data?.personality_profiles || [];
  const activeProfile = profiles[selectedProfileIdx] || profiles[0];
  const featuredExams = data?.featured_exams || [];
  const featuredPersonality = data?.featured_personality || [];
  const difficultyBreakdown = data?.difficulty_breakdown || [];
  const personalityHistory = data?.recent_personality_history || [];
  const milestones = data?.milestone_progress || [];

  const handleLaunchTemplate = (a: Assessment) => {
    navigate("/pre-exam", {
      state: {
        config: {
          assessment_id: a.id,
          assessment_title: a.title,
          category: a.category === "iq_reasoning" ? "iq_reasoning" : "general_knowledge",
          subcategories: a.subcategories,
          difficulty: a.default_difficulty,
          question_count: a.question_count,
          duration_minutes: a.duration_minutes,
          exam_mode: a.adaptive_enabled ? "adaptive" : "standard",
          proctoring_policy: a.proctoring_policy,
        },
      },
    });
  };

  const handleRecommendationLaunch = (rec: DashboardAnalytics["recommendations"][number]) => {
    if (rec.category === "personality") {
      if (rec.personality_type) {
        startPersonalityMut.mutate(rec.personality_type);
      } else {
        navigate("/assessments");
      }
      return;
    }
    navigate("/configure-exam", { state: rec });
  };

  // Merge unified recent activity items chronologically
  const unifiedActivity = [
    ...(activityFilter !== "personality"
      ? (data?.recent_history || []).map((r) => ({
          kind: "exam" as const,
          id: r.session_id,
          title: r.title,
          subtitle: `${r.category.replace(/_/g, " ")} · ${new Date(r.submitted_at).toLocaleDateString()}`,
          metric: `${r.accuracy_pct}%`,
          badge: r.review_status,
          link: `/results/${r.session_id}`,
          ts: new Date(r.submitted_at).getTime(),
        }))
      : []),
    ...(activityFilter !== "exams"
      ? personalityHistory.map((p) => ({
          kind: "personality" as const,
          id: p.session_id,
          title: p.title,
          subtitle: `Personality Reflection · ${new Date(p.created_at).toLocaleDateString()}`,
          metric: p.top_trait ? `${p.top_trait} ${p.top_score ?? ""}` : "Profile Ready",
          badge: "completed",
          link: `/personality/report/${p.session_id}`,
          ts: new Date(p.created_at).getTime(),
        }))
      : []),
  ]
    .sort((a, b) => b.ts - a.ts)
    .slice(0, 8);

  const visibleExams =
    launchFilter === "personality"
      ? []
      : featuredExams.filter((e) => launchFilter === "all" || e.category === launchFilter).slice(0, launchFilter === "all" ? 4 : 6);

  const visiblePersonality =
    launchFilter === "general_knowledge" || launchFilter === "iq_reasoning"
      ? []
      : featuredPersonality.slice(0, launchFilter === "all" ? 4 : 12);

  return (
    <DashboardLayout>
      <div className="space-y-6">
        {/* Executive Header */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6">
          <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <div className="flex flex-wrap items-center gap-2 text-xs font-medium text-slate-500">
                <span className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5 text-slate-700">
                  Learner Workspace
                </span>
                <span>·</span>
                <span>Preferred Difficulty: <strong className="capitalize text-slate-700">{user?.preferred_difficulty || "medium"}</strong></span>
                {user?.organization && (
                  <>
                    <span>·</span>
                    <span>{user.organization}</span>
                  </>
                )}
              </div>
              <h1 className="mt-2 text-2xl font-bold tracking-tight text-slate-900">
                Welcome back, {user?.full_name || "Learner"}
              </h1>
              <p className="mt-1 text-sm text-slate-600">
                Monitor General Knowledge &amp; IQ proficiency, launch proctored examinations, and explore behavioral trait profiles.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2.5">
              {data?.active_session_id && (
                <button
                  type="button"
                  onClick={() => navigate(`/exam/${data.active_session_id}`)}
                  className="inline-flex items-center gap-2 rounded-lg border border-amber-300 bg-amber-50 px-4 py-2 text-sm font-semibold text-amber-900 hover:bg-amber-100 transition-colors"
                >
                  <PlayCircle className="h-4 w-4" />
                  Resume Active Exam
                </button>
              )}
              <button
                type="button"
                onClick={() => {
                  setSharePrefill(null);
                  setShareModalOpen(true);
                }}
                className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800 transition-colors"
              >
                <Share2 className="h-4 w-4" />
                Share Exam Link
              </button>
              <Link
                to="/configure-exam"
                className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 transition-colors"
              >
                <Sliders className="h-4 w-4 text-slate-500" />
                Custom Builder
              </Link>
              <Link
                to="/assessments"
                className="inline-flex items-center gap-2 rounded-lg bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 transition-colors"
              >
                Explore All Exams
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </div>
        </div>

        {/* 4 Executive KPI Cards */}
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500">Assessments Completed</span>
              <CheckCircle2 className="h-4 w-4 text-blue-700" />
            </div>
            <p className="mt-2 font-mono text-2xl font-bold text-slate-900 tabular-nums">
              {data?.total_assessments_completed ?? 0}
            </p>
            <p className="mt-1 text-[11px] text-slate-500">
              {data?.total_knowledge_exams ?? 0} timed exams · {data?.total_personality_profiles ?? 0} personality
            </p>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500">Average Accuracy</span>
              <TrendingUp className="h-4 w-4 text-blue-700" />
            </div>
            <p className="mt-2 font-mono text-2xl font-bold text-slate-900 tabular-nums">
              {`${data?.average_score ?? 0}%`}
            </p>
            <p className="mt-1 inline-flex items-center gap-1 text-[11px] text-slate-500">
              <Gauge className="h-3 w-3 text-slate-400" />
              Avg pace: {data?.avg_time_per_question_sec ?? 0}s / question
            </p>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500">Best Exam Score</span>
              <Award className="h-4 w-4 text-emerald-700" />
            </div>
            <p className="mt-2 font-mono text-2xl font-bold text-slate-900 tabular-nums">
              {`${data?.best_score ?? 0}%`}
            </p>
            <p className="mt-1 inline-flex items-center gap-1 text-[11px] text-slate-500">
              <ShieldCheck className="h-3 w-3 text-emerald-600" />
              Integrity pass rate: {data?.integrity_clean_rate_pct ?? 100}%
            </p>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500">Personality Profiles</span>
              <Compass className="h-4 w-4 text-blue-700" />
            </div>
            <p className="mt-2 font-mono text-2xl font-bold text-slate-900 tabular-nums">
              {data?.total_personality_profiles ?? 0}
            </p>
            <p className="mt-1 text-[11px] text-slate-500">
              {featuredPersonality.filter((p) => p.completed_count > 0).length} of {featuredPersonality.length || 12} frameworks explored
            </p>
          </div>
        </div>

        {/* Workspace Tab Navigation */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-2.5">
          <div className="flex flex-wrap items-center gap-2">
            {[
              { id: "overview", label: "Overview", icon: LayoutGrid },
              { id: "knowledge", label: "Knowledge & IQ Analytics", icon: Brain },
              { id: "personality", label: "Personality Studio", icon: Compass },
            ].map((tab) => {
              const Icon = tab.icon;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id as typeof activeTab)}
                  className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-semibold transition-colors ${
                    activeTab === tab.id
                      ? "bg-slate-900 text-white"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {tab.label}
                </button>
              );
            })}
          </div>
          <Link to="/history" className="text-xs font-semibold text-blue-700 hover:underline">
            Full Assessment Archive &rarr;
          </Link>
        </div>

        {isLoading ? (
          <div className="rounded-xl border border-slate-200 bg-white p-12 text-center text-sm text-slate-500">
            Loading workspace analytics...
          </div>
        ) : activeTab === "overview" ? (
          <div className="space-y-6">
            {/* Quick-Launch Exam & Inventory Hub */}
            <section className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <h2 className="text-sm font-semibold text-slate-900">Quick-Launch Assessment Hub</h2>
                  <p className="text-xs text-slate-500">
                    Start curated General Knowledge exams, Adaptive IQ suites, or non-clinical Personality inventories in one click.
                  </p>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {[
                    { id: "all", label: "Featured" },
                    { id: "general_knowledge", label: "General Knowledge" },
                    { id: "iq_reasoning", label: "IQ & Reasoning" },
                    { id: "personality", label: "Personality" },
                  ].map((f) => (
                    <button
                      key={f.id}
                      type="button"
                      onClick={() => setLaunchFilter(f.id as typeof launchFilter)}
                      className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                        launchFilter === f.id
                          ? "bg-blue-700 text-white"
                          : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                      }`}
                    >
                      {f.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3.5 md:grid-cols-2 lg:grid-cols-4">
                {visibleExams.map((a) => (
                  <div
                    key={a.id}
                    className="flex flex-col justify-between rounded-xl border border-slate-200 bg-slate-50/50 p-4 hover:border-blue-300 transition-colors"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2 text-[11px]">
                        <span className="inline-flex items-center gap-1 rounded bg-blue-50 px-2 py-0.5 font-semibold text-blue-800">
                          <Brain className="h-3 w-3" />
                          {a.category === "iq_reasoning" ? "IQ & Reasoning" : "General Knowledge"}
                        </span>
                        {a.adaptive_enabled && (
                          <span className="rounded bg-emerald-50 px-1.5 py-0.5 font-medium text-emerald-700">
                            Adaptive
                          </span>
                        )}
                      </div>
                      <h3 className="mt-2.5 text-sm font-semibold text-slate-900 line-clamp-2">{a.title}</h3>
                      <p className="mt-1 text-xs text-slate-500 line-clamp-2">{a.description}</p>
                    </div>
                    <div className="mt-4 pt-3 border-t border-slate-200/70 space-y-2.5">
                      <div className="flex items-center justify-between text-[11px] text-slate-500">
                        <span className="inline-flex items-center gap-1">
                          <Clock className="h-3 w-3" /> {a.duration_minutes}m · {a.question_count} Qs
                        </span>
                        <span>{a.proctoring_policy?.webcam_required ? "Webcam" : "Browser Guard"}</span>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => handleLaunchTemplate(a)}
                          className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg bg-slate-900 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                        >
                          Start Exam
                          <ArrowRight className="h-3 w-3" />
                        </button>
                        <button
                          type="button"
                          title="Share invite link"
                          onClick={() => {
                            setSharePrefill({
                              target_kind: "assessment_template",
                              title: a.title,
                              description: a.description,
                              assessment_id: a.id,
                              category: a.category === "iq_reasoning" ? "iq_reasoning" : "general_knowledge",
                              subcategories: a.subcategories,
                              difficulty: a.default_difficulty,
                              question_count: a.question_count,
                              duration_minutes: a.duration_minutes,
                              exam_mode: a.adaptive_enabled ? "adaptive" : "standard",
                            });
                            setShareModalOpen(true);
                          }}
                          className="inline-flex items-center justify-center rounded-lg bg-slate-800 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-slate-700"
                        >
                          <Share2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  </div>
                ))}

                {visiblePersonality.map((p) => (
                  <div
                    key={p.slug}
                    className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4 hover:border-slate-400 transition-colors"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2 text-[11px]">
                        <span className="inline-flex items-center gap-1 rounded bg-slate-100 px-2 py-0.5 font-semibold text-slate-700">
                          <Compass className="h-3 w-3" />
                          Personality
                        </span>
                        {p.completed_count > 0 && (
                          <span className="rounded bg-emerald-50 px-1.5 py-0.5 font-medium text-emerald-700">
                            Completed
                          </span>
                        )}
                      </div>
                      <h3 className="mt-2.5 text-sm font-semibold text-slate-900 line-clamp-2">{p.title}</h3>
                      <p className="mt-1 text-xs text-slate-500 line-clamp-2">{p.description}</p>
                    </div>
                    <div className="mt-4 pt-3 border-t border-slate-100 space-y-2.5">
                      <div className="flex items-center justify-between text-[11px] text-slate-500">
                        <span>{p.item_count} Likert items</span>
                        <span>Untimed</span>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          disabled={startPersonalityMut.isPending}
                          onClick={() => startPersonalityMut.mutate(p.slug)}
                          className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg bg-slate-900 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 shadow-sm disabled:opacity-60"
                        >
                          Start Inventory
                          <ArrowRight className="h-3 w-3" />
                        </button>
                        <button
                          type="button"
                          title="Share personality link"
                          onClick={() => {
                            setSharePrefill({
                              target_kind: "personality",
                              title: p.title,
                              description: p.description,
                              personality_type: p.slug,
                              scale_points: 7,
                              category: "personality",
                            });
                            setShareModalOpen(true);
                          }}
                          className="inline-flex items-center justify-center rounded-lg bg-slate-800 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-slate-700"
                        >
                          <Share2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </section>

            {/* Charts Row */}
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <div className="rounded-xl border border-slate-200 bg-white p-5">
                <div className="flex items-center justify-between">
                  <div>
                    <h2 className="text-sm font-semibold text-slate-900">Performance Score Trend</h2>
                    <p className="text-xs text-slate-500">Raw accuracy vs difficulty-weighted score across timed exams</p>
                  </div>
                </div>
                <div className="mt-4 h-64">
                  {(data?.score_trend || []).length === 0 ? (
                    <div className="flex h-full flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-slate-200 bg-slate-50/50 p-6 text-center">
                      <TrendingUp className="h-6 w-6 text-slate-400" />
                      <p className="text-xs font-medium text-slate-700">No timed examination scores recorded yet</p>
                      <p className="text-[11px] text-slate-500 max-w-xs">
                        Launch any General Knowledge or IQ exam above to track score and difficulty progression.
                      </p>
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
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-sm font-semibold text-slate-900">
                      {masteryView === "topic" ? "Subcategory Topic Mastery" : "Difficulty Accuracy Breakdown"}
                    </h2>
                    <p className="text-xs text-slate-500">
                      {masteryView === "topic"
                        ? "Accuracy percentage across attempted domains"
                        : "Performance comparison across Easy, Medium & Hard tiers"}
                    </p>
                  </div>
                  <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
                    <button
                      type="button"
                      onClick={() => setMasteryView("topic")}
                      className={`rounded-md px-2.5 py-1 font-medium ${masteryView === "topic" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"}`}
                    >
                      By Topic
                    </button>
                    <button
                      type="button"
                      onClick={() => setMasteryView("difficulty")}
                      className={`rounded-md px-2.5 py-1 font-medium ${masteryView === "difficulty" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"}`}
                    >
                      By Difficulty
                    </button>
                  </div>
                </div>

                <div className="mt-4 h-64">
                  {masteryView === "topic" ? (
                    (data?.category_mastery || []).length === 0 ? (
                      <div className="flex h-full flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-slate-200 bg-slate-50/50 p-6 text-center">
                        <BookOpen className="h-6 w-6 text-slate-400" />
                        <p className="text-xs font-medium text-slate-700">Topic mastery analytics appear after your first exam</p>
                        <Link to="/assessments" className="text-xs font-semibold text-blue-700 hover:underline">
                          Browse 21 GK &amp; IQ domains &rarr;
                        </Link>
                      </div>
                    ) : (
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={data?.category_mastery} layout="vertical" margin={{ left: 24 }}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                          <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 11, fill: "#64748b" }} />
                          <YAxis dataKey="category" type="category" width={125} tick={{ fontSize: 11, fill: "#334155" }} />
                          <Tooltip />
                          <Bar dataKey="accuracy" name="Accuracy %" fill="#1d4ed8" radius={[0, 4, 4, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    )
                  ) : difficultyBreakdown.length === 0 ? (
                    <div className="flex h-full items-center justify-center rounded-lg border border-dashed border-slate-200 bg-slate-50/50 text-xs text-slate-500">
                      Difficulty tier breakdown unlocks after completing a timed exam.
                    </div>
                  ) : (
                    <div className="flex h-full flex-col justify-center space-y-4">
                      {difficultyBreakdown.map((d) => (
                        <div key={d.difficulty} className="space-y-1.5">
                          <div className="flex items-center justify-between text-xs font-medium">
                            <span className="text-slate-800">{d.difficulty} Questions</span>
                            <span className="font-mono text-slate-700">
                              {d.accuracy}% ({d.attempts} attempted)
                            </span>
                          </div>
                          <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
                            <div
                              className={`h-full rounded-full ${
                                d.difficulty === "Easy"
                                  ? "bg-emerald-600"
                                  : d.difficulty === "Medium"
                                    ? "bg-blue-600"
                                    : "bg-slate-800"
                              }`}
                              style={{ width: `${d.accuracy}%` }}
                            />
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>

            {/* Lower Split: Unified Activity + Recommendations + Milestones */}
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
              <div className="lg:col-span-2 rounded-xl border border-slate-200 bg-white p-5">
                <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
                  <div>
                    <h2 className="text-sm font-semibold text-slate-900">Recent Assessment Activity</h2>
                    <p className="text-xs text-slate-500">Unified timeline of Knowledge/IQ scorecards and Personality reports</p>
                  </div>
                  <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
                    {[
                      { id: "all", label: "All" },
                      { id: "exams", label: "Exams" },
                      { id: "personality", label: "Personality" },
                    ].map((f) => (
                      <button
                        key={f.id}
                        type="button"
                        onClick={() => setActivityFilter(f.id as typeof activityFilter)}
                        className={`rounded-md px-2.5 py-1 font-medium ${activityFilter === f.id ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"}`}
                      >
                        {f.label}
                      </button>
                    ))}
                  </div>
                </div>

                {unifiedActivity.length === 0 ? (
                  <div className="py-10 text-center text-xs text-slate-400">
                    No completed assessments yet. Choose an exam or personality inventory above to begin.
                  </div>
                ) : (
                  <div className="divide-y divide-slate-100">
                    {unifiedActivity.map((item) => (
                      <div key={`${item.kind}-${item.id}`} className="flex items-center justify-between gap-3 py-3 text-sm">
                        <div className="min-w-0">
                          <div className="flex items-center gap-2">
                            <span
                              className={`inline-flex items-center rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                                item.kind === "personality" ? "bg-slate-100 text-slate-700" : "bg-blue-50 text-blue-800"
                              }`}
                            >
                              {item.kind === "personality" ? "Personality" : "Exam"}
                            </span>
                            <Link to={item.link} className="truncate font-medium text-slate-900 hover:text-blue-700">
                              {item.title}
                            </Link>
                          </div>
                          <p className="mt-0.5 text-xs text-slate-500 capitalize">{item.subtitle}</p>
                        </div>
                        <div className="shrink-0 text-right">
                          <span className="font-mono text-xs font-semibold text-slate-900">{item.metric}</span>
                          <div className="mt-0.5 flex items-center justify-end gap-2">
                            <span className="text-[11px] capitalize text-slate-500">{item.badge}</span>
                            <Link to={item.link} className="text-[11px] font-semibold text-blue-700 hover:underline">
                              Report
                            </Link>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="space-y-4">
                <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
                  <div className="flex items-center gap-1.5">
                    <Sparkles className="h-4 w-4 text-blue-700" />
                    <h2 className="text-sm font-semibold text-slate-900">Recommended Next Steps</h2>
                  </div>
                  {(data?.recommendations || []).map((rec) => (
                    <div key={rec.title} className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                      <p className="text-xs font-semibold text-slate-900">{rec.title}</p>
                      <p className="mt-1 text-xs text-slate-600 leading-relaxed">{rec.reason}</p>
                      <button
                        type="button"
                        onClick={() => handleRecommendationLaunch(rec)}
                        className="mt-2 text-xs font-semibold text-blue-700 hover:underline"
                      >
                        Launch Now &rarr;
                      </button>
                    </div>
                  ))}
                </div>

                <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
                  <h2 className="text-sm font-semibold text-slate-900">Milestones &amp; Progress</h2>
                  {milestones.length > 0 ? (
                    <div className="space-y-2.5">
                      {milestones.map((m) => (
                        <div
                          key={m.id}
                          className={`rounded-lg border p-2.5 ${
                            m.unlocked ? "border-emerald-200 bg-emerald-50/50" : "border-slate-200 bg-slate-50/50"
                          }`}
                        >
                          <div className="flex items-center justify-between text-xs font-semibold">
                            <span className={m.unlocked ? "text-emerald-900" : "text-slate-700"}>{m.title}</span>
                            <span className="font-mono text-[11px] text-slate-600">{m.progress_label}</span>
                          </div>
                          <p className="mt-0.5 text-[11px] text-slate-500">{m.description}</p>
                          <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-200">
                            <div
                              className={`h-full rounded-full ${m.unlocked ? "bg-emerald-600" : "bg-blue-600"}`}
                              style={{ width: `${m.progress_pct}%` }}
                            />
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : (data?.achievements || []).length === 0 ? (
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
                        <YAxis dataKey="category" type="category" width={120} tick={{ fontSize: 11, fill: "#334155" }} />
                        <Tooltip />
                        <Bar dataKey="accuracy" name="Accuracy %" fill="#2563eb" radius={[0, 4, 4, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  )}
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <div className="flex items-center justify-between mb-3">
                <h2 className="text-sm font-semibold text-slate-900">Completed Knowledge &amp; IQ Examinations</h2>
                <Link to="/history" className="text-xs font-medium text-blue-700 hover:underline">View full archive</Link>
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
          </div>
        ) : (
          <div className="space-y-6">
            <div className="rounded-xl border border-slate-200 bg-white p-6">
              {!activeProfile ? (
                <div className="py-10 text-center space-y-3">
                  <Compass className="mx-auto h-9 w-9 text-slate-400" />
                  <h2 className="text-base font-semibold text-slate-900">No Personality Profile Yet</h2>
                  <p className="mx-auto max-w-md text-sm text-slate-600">
                    Complete any of the {featuredPersonality.length || 12} non-clinical self-reflection inventories
                    (Big Five, Learning Preference, Stress Resilience, Creativity, Leadership, Emotional Intelligence)
                    to visualize your normalized 0–100 trait radar.
                  </p>
                  <button
                    type="button"
                    onClick={() => startPersonalityMut.mutate("big_five")}
                    className="inline-flex items-center gap-2 rounded-lg bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800"
                  >
                    Start Big Five Inventory
                    <ArrowRight className="h-4 w-4" />
                  </button>
                </div>
              ) : (
                <div className="space-y-5">
                  {profiles.length > 1 && (
                    <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 pb-4">
                      <span className="text-xs font-semibold uppercase tracking-wider text-slate-400 mr-1">
                        Saved Profiles:
                      </span>
                      {profiles.map((prof, idx) => (
                        <button
                          key={prof.session_id}
                          type="button"
                          onClick={() => setSelectedProfileIdx(idx)}
                          className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                            idx === selectedProfileIdx
                              ? "bg-slate-900 text-white"
                              : "border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                          }`}
                        >
                          {prof.title.replace(" Assessment", "").replace(" Inventory", "")}
                        </button>
                      ))}
                    </div>
                  )}

                  <div className="grid grid-cols-1 gap-8 lg:grid-cols-12 items-center">
                    <div className="lg:col-span-6 h-72">
                      <ResponsiveContainer width="100%" height="100%">
                        <RadarChart data={activeProfile.trait_scores}>
                          <PolarGrid stroke="#cbd5e1" />
                          <PolarAngleAxis dataKey="trait" tick={{ fontSize: 11, fill: "#334155" }} />
                          <PolarRadiusAxis domain={[0, 100]} tick={{ fontSize: 10 }} />
                          <Radar name={activeProfile.title} dataKey="score" stroke="#1d4ed8" fill="#3b82f6" fillOpacity={0.28} />
                          <Tooltip />
                        </RadarChart>
                      </ResponsiveContainer>
                    </div>
                    <div className="lg:col-span-6 space-y-4">
                      <div>
                        <span className="text-xs font-semibold uppercase tracking-wider text-blue-700">
                          Behavioral Profile Snapshot
                        </span>
                        <h2 className="text-lg font-bold text-slate-900">{activeProfile.title}</h2>
                        <p className="mt-1.5 text-sm text-slate-600">{activeProfile.overall_summary}</p>
                      </div>
                      <div className="space-y-2">
                        {activeProfile.trait_scores.map((t) => (
                          <div key={t.trait} className="space-y-1">
                            <div className="flex justify-between text-xs font-medium">
                              <span className="text-slate-700">{t.trait}</span>
                              <span className="font-mono text-slate-900">
                                {t.score}/100 ({t.band})
                              </span>
                            </div>
                            <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                              <div className="h-full bg-blue-600 rounded-full" style={{ width: `${t.score}%` }} />
                            </div>
                          </div>
                        ))}
                      </div>
                      <div className="flex flex-wrap gap-3 pt-2">
                        <Link
                          to={`/personality/report/${activeProfile.session_id}`}
                          className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
                        >
                          <FileText className="h-3.5 w-3.5" />
                          Open Full Report &amp; PDF
                        </Link>
                        <Link
                          to="/assessments"
                          className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                        >
                          Explore All Inventories
                        </Link>
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </div>

            {featuredPersonality.length > 0 && (
              <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">
                    Available Personality &amp; Behavioral Frameworks ({featuredPersonality.length})
                  </h3>
                  <p className="text-xs text-slate-500">
                    Non-clinical self-assessments normalized across distinct behavioral traits.
                  </p>
                </div>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  {featuredPersonality.map((p) => (
                    <div key={p.slug} className="flex flex-col justify-between rounded-xl border border-slate-200 bg-slate-50/50 p-4">
                      <div>
                        <div className="flex items-center justify-between text-[11px]">
                          <span className="font-semibold text-slate-500">{p.dimensions.length} traits</span>
                          {p.completed_count > 0 && (
                            <span className="rounded bg-emerald-50 px-1.5 py-0.5 font-semibold text-emerald-700">
                              Done ({p.completed_count}x)
                            </span>
                          )}
                        </div>
                        <p className="mt-1.5 text-sm font-semibold text-slate-900">{p.title}</p>
                        <p className="mt-1 text-xs text-slate-600 line-clamp-2">{p.description}</p>
                      </div>
                      <div className="mt-3 flex items-center gap-1.5">
                        <button
                          type="button"
                          disabled={startPersonalityMut.isPending}
                          onClick={() => startPersonalityMut.mutate(p.slug)}
                          className="flex-1 rounded-lg bg-slate-900 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 shadow-sm disabled:opacity-60"
                        >
                          {p.completed_count > 0 ? "Retake Inventory" : "Start Inventory"}
                        </button>
                        <button
                          type="button"
                          title="Share personality link"
                          onClick={() => {
                            setSharePrefill({
                              target_kind: "personality",
                              title: p.title,
                              description: p.description,
                              personality_type: p.slug,
                              scale_points: 7,
                              category: "personality",
                            });
                            setShareModalOpen(true);
                          }}
                          className="inline-flex items-center justify-center rounded-lg bg-slate-800 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-slate-700"
                        >
                          <Share2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
      <ShareExamModal
        open={shareModalOpen}
        onClose={() => setShareModalOpen(false)}
        prefill={sharePrefill}
      />
    </DashboardLayout>
  );
}
