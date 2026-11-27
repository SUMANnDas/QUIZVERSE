import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowRight, Brain, Clock, Compass, Shield, Sliders } from "lucide-react";
import { DashboardLayout } from "../layouts/DashboardLayout";
import { useToast } from "../context/ToastContext";
import { ApiError, apiRequest } from "../services/api";
import type { Assessment, CatalogMetadata, PersonalitySession } from "../types";

export function AssessmentSelectionPage() {
  const navigate = useNavigate();
  const { pushToast } = useToast();
  const [filterCat, setFilterCat] = useState<"all" | "general_knowledge" | "iq_reasoning" | "personality">("all");

  const { data: catalog } = useQuery({
    queryKey: ["catalog"],
    queryFn: () => apiRequest<CatalogMetadata>("/assessments/catalog", { skipAuth: true }),
  });

  const { data: templates = [] } = useQuery({
    queryKey: ["assessments"],
    queryFn: () => apiRequest<Assessment[]>("/assessments/"),
  });

  const startPersonalityMut = useMutation({
    mutationFn: (slug: string) =>
      apiRequest<PersonalitySession>("/personality/start", {
        method: "POST",
        body: JSON.stringify({ assessment_type: slug }),
      }),
    onSuccess: (session) => {
      navigate(`/personality/${session.session_id}`, { state: { session } });
    },
    onError: (err) => {
      pushToast(err instanceof ApiError ? err.message : "Could not start personality session", "error");
    },
  });

  const filteredTemplates = templates.filter((t) => filterCat === "all" || t.category === filterCat);
  const showPersonality = filterCat === "all" || filterCat === "personality";

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-xl font-bold text-slate-900">Assessment Catalog</h1>
            <p className="text-sm text-slate-600">Select a curated examination, build a custom assessment, or start a personality reflection.</p>
          </div>
          <button
            type="button"
            onClick={() => navigate("/configure-exam")}
            className="inline-flex items-center gap-2 rounded-lg bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800"
          >
            <Sliders className="h-4 w-4" />
            Custom Exam Builder
          </button>
        </div>

        <div className="flex flex-wrap gap-2">
          {[
            { id: "all", label: "All Assessments" },
            { id: "general_knowledge", label: "General Knowledge" },
            { id: "iq_reasoning", label: "IQ & Logical Reasoning" },
            { id: "personality", label: "Personality & Work Style" },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setFilterCat(tab.id as typeof filterCat)}
              className={`rounded-lg px-3.5 py-1.5 text-sm font-medium border transition-colors ${
                filterCat === tab.id
                  ? "border-slate-900 bg-slate-900 text-white"
                  : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* Curated Knowledge & IQ Templates */}
        {filterCat !== "personality" && (
          <section className="space-y-3">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
              Timed Knowledge &amp; IQ Examinations
            </h2>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
              {filteredTemplates.map((a) => (
                <div key={a.id} className="rounded-xl border border-slate-200 bg-white p-5 flex flex-col justify-between">
                  <div>
                    <div className="flex items-center justify-between text-xs">
                      <span className="inline-flex items-center gap-1 rounded-md bg-blue-50 px-2 py-0.5 font-medium text-blue-800">
                        <Brain className="h-3.5 w-3.5" />
                        {a.category === "iq_reasoning" ? "IQ & Reasoning" : "General Knowledge"}
                      </span>
                      {a.adaptive_enabled && (
                        <span className="rounded-md bg-emerald-50 px-2 py-0.5 font-medium text-emerald-800">Adaptive</span>
                      )}
                    </div>
                    <h3 className="mt-3 text-base font-semibold text-slate-900">{a.title}</h3>
                    <p className="mt-1.5 text-xs text-slate-600 leading-relaxed">{a.description}</p>
                  </div>
                  <div className="mt-5 pt-4 border-t border-slate-100 space-y-3">
                    <div className="flex items-center justify-between text-xs text-slate-500">
                      <span className="inline-flex items-center gap-1"><Clock className="h-3.5 w-3.5" /> {a.duration_minutes} min · {a.question_count} Qs</span>
                      <span className="inline-flex items-center gap-1"><Shield className="h-3.5 w-3.5" /> {a.proctoring_policy.webcam_required ? "Webcam Proctored" : "Browser Guard"}</span>
                    </div>
                    <button
                      type="button"
                      onClick={() =>
                        navigate("/pre-exam", {
                          state: {
                            config: {
                              assessment_id: a.id,
                              assessment_title: a.title,
                              category: a.category,
                              difficulty: a.default_difficulty,
                              question_count: a.question_count,
                              duration_minutes: a.duration_minutes,
                              exam_mode: a.adaptive_enabled ? "adaptive" : "standard",
                              proctoring_policy: a.proctoring_policy,
                            },
                          },
                        })
                      }
                      className="w-full inline-flex items-center justify-center gap-1.5 rounded-lg bg-slate-900 py-2 text-xs font-semibold text-white hover:bg-slate-800"
                    >
                      Continue to Pre-Exam Check
                      <ArrowRight className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Personality Frameworks */}
        {showPersonality && (
          <section className="space-y-3 pt-2">
            <div>
              <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
                Personality &amp; Behavioral Self-Assessments (Non-Clinical)
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Untimed 5-point Likert reflection inventories normalized on a 0–100 scale.
              </p>
            </div>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
              {(catalog?.personality_assessments || []).map((p) => (
                <div key={p.slug} className="rounded-xl border border-slate-200 bg-white p-5 flex flex-col justify-between">
                  <div>
                    <div className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-slate-100 text-slate-700">
                      <Compass className="h-4 w-4" />
                    </div>
                    <h3 className="mt-3 text-sm font-semibold text-slate-900">{p.title}</h3>
                    <p className="mt-1.5 text-xs text-slate-600 leading-relaxed">{p.description}</p>
                  </div>
                  <button
                    type="button"
                    disabled={startPersonalityMut.isPending}
                    onClick={() => startPersonalityMut.mutate(p.slug)}
                    className="mt-4 w-full rounded-lg border border-slate-300 bg-white py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50"
                  >
                    Start Inventory ({p.item_count} statements)
                  </button>
                </div>
              ))}
            </div>
          </section>
        )}
      </div>
    </DashboardLayout>
  );
}
