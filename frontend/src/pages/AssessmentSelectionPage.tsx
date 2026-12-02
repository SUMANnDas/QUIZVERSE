import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowRight, Brain, CheckCircle2, Clock, Compass, Search, Share2, Shield, Sliders } from "lucide-react";
import { DashboardLayout } from "../layouts/DashboardLayout";
import { ShareExamModal, type SharePrefill } from "../components/ShareExamModal";
import { useToast } from "../context/ToastContext";
import { ApiError, apiRequest } from "../services/api";
import type { Assessment, CatalogMetadata, PersonalitySession } from "../types";

export function AssessmentSelectionPage() {
  const navigate = useNavigate();
  const { pushToast } = useToast();
  const [filterCat, setFilterCat] = useState<"all" | "general_knowledge" | "iq_reasoning" | "personality">("all");
  const [modeFilter, setModeFilter] = useState<"all" | "adaptive" | "standard">("all");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [scalePoints, setScalePoints] = useState<5 | 7>(7);
  const [shareModalOpen, setShareModalOpen] = useState(false);
  const [sharePrefill, setSharePrefill] = useState<SharePrefill | null>(null);

  const { data: catalog } = useQuery({
    queryKey: ["catalog"],
    queryFn: () => apiRequest<CatalogMetadata>("/assessments/catalog", { skipAuth: true }),
  });

  const { data: templates = [] } = useQuery({
    queryKey: ["assessments"],
    queryFn: () => apiRequest<Assessment[]>("/assessments/"),
  });

  const { data: persHistory } = useQuery({
    queryKey: ["my-personality-history-badges"],
    queryFn: () => apiRequest<{ items: { assessment_type: string }[] }>("/personality/history/me?page=1&page_size=50"),
  });

  const completedPersonalityTypes = useMemo(() => {
    const counts = new Map<string, number>();
    for (const item of persHistory?.items || []) {
      counts.set(item.assessment_type, (counts.get(item.assessment_type) || 0) + 1);
    }
    return counts;
  }, [persHistory]);

  const startPersonalityMut = useMutation({
    mutationFn: (slug: string) =>
      apiRequest<PersonalitySession>("/personality/start", {
        method: "POST",
        body: JSON.stringify({ assessment_type: slug, scale_points: scalePoints }),
      }),
    onSuccess: (session) => {
      navigate(`/personality/${session.session_id}`, { state: { session } });
    },
    onError: (err) => {
      pushToast(err instanceof ApiError ? err.message : "Could not start personality session", "error");
    },
  });

  const q = searchQuery.trim().toLowerCase();

  const filteredTemplates = templates.filter((t) => {
    if (filterCat !== "all" && t.category !== filterCat) return false;
    if (modeFilter === "adaptive" && !t.adaptive_enabled) return false;
    if (modeFilter === "standard" && t.adaptive_enabled) return false;
    if (!q) return true;
    return (
      t.title.toLowerCase().includes(q) ||
      t.description.toLowerCase().includes(q) ||
      t.subcategories.some((s) => s.toLowerCase().includes(q))
    );
  });

  const personalityList = (catalog?.personality_assessments || []).filter((p) => {
    if (!q) return true;
    return (
      p.title.toLowerCase().includes(q) ||
      p.description.toLowerCase().includes(q) ||
      p.dimensions.some((d) => d.toLowerCase().includes(q))
    );
  });

  const showPersonality = filterCat === "all" || filterCat === "personality";
  const gkCount = templates.filter((t) => t.category === "general_knowledge").length;
  const iqCount = templates.filter((t) => t.category === "iq_reasoning").length;
  const persCount = (catalog?.personality_assessments || []).length;

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-xl font-bold text-slate-900">Assessment Catalog</h1>
            <p className="text-sm text-slate-600">
              Select a domain-focused GK or IQ exam, build a custom session, or complete a behavioral reflection inventory.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => {
                setSharePrefill(null);
                setShareModalOpen(true);
              }}
              className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800"
            >
              <Share2 className="h-4 w-4" />
              Share Exam Link
            </button>
            <button
              type="button"
              onClick={() => navigate("/configure-exam")}
              className="inline-flex items-center gap-2 rounded-lg bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800"
            >
              <Sliders className="h-4 w-4" />
              Custom Exam Builder
            </button>
          </div>
        </div>

        {/* Search & Filters */}
        <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-3">
          <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
            <div className="relative flex-1 max-w-md">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search exams, topics (e.g. Science, Logic, Big Five)..."
                className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-blue-600 focus:outline-none"
              />
            </div>
            {filterCat !== "personality" && (
              <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
                {[
                  { id: "all", label: "All Modes" },
                  { id: "standard", label: "Standard Timed" },
                  { id: "adaptive", label: "Adaptive Difficulty" },
                ].map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => setModeFilter(m.id as typeof modeFilter)}
                    className={`rounded-md px-2.5 py-1.5 font-medium ${modeFilter === m.id ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"}`}
                  >
                    {m.label}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="flex flex-wrap gap-2">
            {[
              { id: "all", label: `All Assessments (${templates.length + persCount})` },
              { id: "general_knowledge", label: `General Knowledge (${gkCount})` },
              { id: "iq_reasoning", label: `IQ & Logical Reasoning (${iqCount})` },
              { id: "personality", label: `Personality & Behavioral (${persCount})` },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setFilterCat(tab.id as typeof filterCat)}
                className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold border transition-colors ${
                  filterCat === tab.id
                    ? "border-slate-900 bg-slate-900 text-white"
                    : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        {/* Curated Knowledge & IQ Templates */}
        {filterCat !== "personality" && (
          <section className="space-y-3">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
              Timed Knowledge &amp; IQ Examinations ({filteredTemplates.length})
            </h2>
            {filteredTemplates.length === 0 ? (
              <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
                No Knowledge or IQ exams matched your current filter.
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
                {filteredTemplates.map((a) => (
                  <div key={a.id} className="rounded-xl border border-slate-200 bg-white p-5 flex flex-col justify-between">
                    <div>
                      <div className="flex items-center justify-between text-xs">
                        <span className="inline-flex items-center gap-1 rounded-md bg-blue-50 px-2 py-0.5 font-medium text-blue-800">
                          <Brain className="h-3.5 w-3.5" />
                          {a.category === "iq_reasoning" ? "IQ & Reasoning" : "General Knowledge"}
                        </span>
                        <div className="flex items-center gap-1.5">
                          <span className="rounded-md bg-slate-100 px-2 py-0.5 font-medium capitalize text-slate-700">
                            {a.default_difficulty}
                          </span>
                          {a.adaptive_enabled && (
                            <span className="rounded-md bg-emerald-50 px-2 py-0.5 font-medium text-emerald-800">
                              Adaptive
                            </span>
                          )}
                        </div>
                      </div>
                      <h3 className="mt-3 text-base font-semibold text-slate-900">{a.title}</h3>
                      <p className="mt-1.5 text-xs text-slate-600 leading-relaxed">{a.description}</p>

                      {a.subcategories.length > 0 && (
                        <div className="mt-3 flex flex-wrap gap-1.5">
                          {a.subcategories.slice(0, 4).map((sub) => (
                            <span key={sub} className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                              {sub}
                            </span>
                          ))}
                          {a.subcategories.length > 4 && (
                            <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-500">
                              +{a.subcategories.length - 4} more
                            </span>
                          )}
                        </div>
                      )}
                    </div>
                    <div className="mt-5 pt-4 border-t border-slate-100 space-y-3">
                      <div className="flex items-center justify-between text-xs text-slate-500">
                        <span className="inline-flex items-center gap-1">
                          <Clock className="h-3.5 w-3.5" /> {a.duration_minutes} min · {a.question_count} Qs
                        </span>
                        <span className="inline-flex items-center gap-1">
                          <Shield className="h-3.5 w-3.5" /> {a.proctoring_policy.webcam_required ? "Webcam Proctored" : "Browser Guard"}
                        </span>
                      </div>
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() =>
                            navigate("/pre-exam", {
                              state: {
                                config: {
                                  assessment_id: a.id,
                                  assessment_title: a.title,
                                  category: a.category,
                                  subcategories: a.subcategories,
                                  difficulty: a.default_difficulty,
                                  question_count: a.question_count,
                                  duration_minutes: a.duration_minutes,
                                  exam_mode: a.adaptive_enabled ? "adaptive" : "standard",
                                  proctoring_policy: a.proctoring_policy,
                                },
                              },
                            })
                          }
                          className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg bg-slate-900 py-2 text-xs font-semibold text-white hover:bg-slate-800"
                        >
                          Continue to Pre-Exam Check
                          <ArrowRight className="h-3.5 w-3.5" />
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
                          className="inline-flex items-center justify-center rounded-lg bg-slate-800 px-3 py-2 text-xs font-semibold text-white hover:bg-slate-700"
                        >
                          <Share2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}

        {/* Personality Frameworks */}
        {showPersonality && (
          <section className="space-y-3 pt-2">
            <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
                  Personality &amp; Behavioral Self-Assessments ({personalityList.length})
                </h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  Non-clinical {scalePoints}-point Likert reflection inventories normalized on a 0–100 scale with downloadable PDF reports.
                </p>
              </div>
              <div className="inline-flex items-center rounded-lg border border-slate-300 bg-slate-900 p-0.5 text-xs">
                <button
                  type="button"
                  onClick={() => setScalePoints(7)}
                  className={`rounded-md px-3 py-1 font-semibold transition-colors ${
                    scalePoints === 7 ? "bg-blue-600 text-white" : "text-slate-300 hover:text-white"
                  }`}
                >
                  7-Point Spectrum
                </button>
                <button
                  type="button"
                  onClick={() => setScalePoints(5)}
                  className={`rounded-md px-3 py-1 font-semibold transition-colors ${
                    scalePoints === 5 ? "bg-blue-600 text-white" : "text-slate-300 hover:text-white"
                  }`}
                >
                  5-Point Classic
                </button>
              </div>
            </div>
            {personalityList.length === 0 ? (
              <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
                No personality inventories matched your search.
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
                {personalityList.map((p) => {
                  const doneCount = completedPersonalityTypes.get(p.slug) || 0;
                  return (
                    <div key={p.slug} className="rounded-xl border border-slate-200 bg-white p-5 flex flex-col justify-between">
                      <div>
                        <div className="flex items-center justify-between">
                          <div className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-slate-100 text-slate-700">
                            <Compass className="h-4 w-4" />
                          </div>
                          {doneCount > 0 && (
                            <span className="inline-flex items-center gap-1 rounded-md bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
                              <CheckCircle2 className="h-3 w-3" />
                              {doneCount}x Done
                            </span>
                          )}
                        </div>
                        <h3 className="mt-3 text-sm font-semibold text-slate-900">{p.title}</h3>
                        <p className="mt-1.5 text-xs text-slate-600 leading-relaxed">{p.description}</p>
                        <div className="mt-3 flex flex-wrap gap-1">
                          {p.dimensions.slice(0, 3).map((dim) => (
                            <span key={dim} className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600">
                              {dim}
                            </span>
                          ))}
                          {p.dimensions.length > 3 && (
                            <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-500">
                              +{p.dimensions.length - 3}
                            </span>
                          )}
                        </div>
                      </div>
                      <div className="mt-4 flex items-center gap-2">
                        <button
                          type="button"
                          disabled={startPersonalityMut.isPending}
                          onClick={() => startPersonalityMut.mutate(p.slug)}
                          className="flex-1 rounded-lg bg-slate-900 py-2 text-xs font-semibold text-white hover:bg-slate-800 shadow-sm disabled:opacity-60"
                        >
                          Start Inventory ({p.item_count} statements)
                        </button>
                        <button
                          type="button"
                          title="Share personality inventory"
                          onClick={() => {
                            setSharePrefill({
                              target_kind: "personality",
                              title: p.title,
                              description: p.description,
                              personality_type: p.slug,
                              scale_points: scalePoints,
                              category: "personality",
                            });
                            setShareModalOpen(true);
                          }}
                          className="inline-flex items-center justify-center rounded-lg bg-slate-800 px-3 py-2 text-xs font-semibold text-white hover:bg-slate-700"
                        >
                          <Share2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </section>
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
