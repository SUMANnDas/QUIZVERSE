import { useLocation, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { PolarAngleAxis, PolarGrid, PolarRadiusAxis, Radar, RadarChart, ResponsiveContainer, Tooltip } from "recharts";
import { Download, Info } from "lucide-react";
import { DashboardLayout } from "../layouts/DashboardLayout";
import { apiRequest, downloadPdfReport } from "../services/api";
import type { PersonalityProfile } from "../types";

export function PersonalityReportPage() {
  const { sessionId = "" } = useParams();
  const location = useLocation();
  const initial = (location.state as { profile?: PersonalityProfile } | null)?.profile;

  const { data: profile, isLoading } = useQuery({
    queryKey: ["personality-profile", sessionId],
    queryFn: () => apiRequest<PersonalityProfile>(`/personality/${sessionId}/profile`),
    initialData: initial,
    enabled: Boolean(sessionId),
  });

  if (isLoading || !profile) {
    return (
      <DashboardLayout>
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Loading personality profile...
        </div>
      </DashboardLayout>
    );
  }

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-6 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <span className="text-xs font-semibold uppercase tracking-wider text-blue-700">Self-Assessment Behavioral Report</span>
            <h1 className="mt-1 text-xl font-bold text-slate-900">{profile.title}</h1>
            <p className="mt-1 text-sm text-slate-600 max-w-2xl">{profile.overall_summary}</p>
          </div>
          <button
            type="button"
            onClick={() => downloadPdfReport(`/personality/${sessionId}/profile/pdf`, `quizverse_personality_${sessionId}.pdf`)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 shrink-0"
          >
            <Download className="h-3.5 w-3.5" />
            Export PDF Report
          </button>
        </div>

        <div className="flex items-start gap-2.5 rounded-xl border border-blue-200 bg-blue-50 p-4 text-xs text-blue-950">
          <Info className="h-4 w-4 text-blue-700 shrink-0 mt-0.5" />
          <span>{profile.disclaimer}</span>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-6">
            <h2 className="text-sm font-semibold text-slate-900">Normalized Trait Radar (0–100)</h2>
            <div className="mt-4 h-72">
              <ResponsiveContainer width="100%" height="100%">
                <RadarChart data={profile.trait_scores}>
                  <PolarGrid stroke="#cbd5e1" />
                  <PolarAngleAxis dataKey="trait" tick={{ fontSize: 11, fill: "#334155" }} />
                  <PolarRadiusAxis domain={[0, 100]} tick={{ fontSize: 10 }} />
                  <Radar name="Score" dataKey="score" stroke="#1d4ed8" fill="#3b82f6" fillOpacity={0.28} />
                  <Tooltip />
                </RadarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
            <h2 className="text-sm font-semibold text-slate-900">Individual Dimension Interpretations</h2>
            <div className="space-y-4">
              {profile.trait_scores.map((t) => (
                <div key={t.trait} className="space-y-1.5">
                  <div className="flex items-center justify-between text-xs font-semibold">
                    <span className="text-slate-900">{t.trait}</span>
                    <span className="font-mono text-blue-700">{t.score}/100 · {t.band}</span>
                  </div>
                  <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                    <div className="h-full rounded-full bg-blue-700" style={{ width: `${t.score}%` }} />
                  </div>
                  <p className="text-xs text-slate-600">{t.interpretation}</p>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
          {[
            { title: "Strength Indicators", items: profile.strength_indicators },
            { title: "Work Environment Preferences", items: profile.work_environment_preferences },
            { title: "Communication Tendencies", items: profile.communication_tendencies },
            { title: "Development Areas", items: profile.development_areas },
          ].map((sec) => (
            <div key={sec.title} className="rounded-xl border border-slate-200 bg-white p-5 space-y-2">
              <h3 className="text-sm font-semibold text-slate-900">{sec.title}</h3>
              <ul className="list-disc pl-4 space-y-1.5 text-xs text-slate-600">
                {sec.items.map((it) => <li key={it}>{it}</li>)}
              </ul>
            </div>
          ))}
        </div>
      </div>
    </DashboardLayout>
  );
}
