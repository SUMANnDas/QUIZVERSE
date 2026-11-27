import { useEffect, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { Info } from "lucide-react";
import { DashboardLayout } from "../layouts/DashboardLayout";
import { useToast } from "../context/ToastContext";
import { ApiError, apiRequest } from "../services/api";
import type { PersonalityProfile, PersonalitySession } from "../types";

const LIKERT_OPTIONS = [
  { val: 1, label: "Strongly Disagree" },
  { val: 2, label: "Disagree" },
  { val: 3, label: "Neutral" },
  { val: 4, label: "Agree" },
  { val: 5, label: "Strongly Agree" },
];

export function PersonalityExamPage() {
  const { sessionId = "" } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const { pushToast } = useToast();

  const navSession = (location.state as { session?: PersonalitySession } | null)?.session || null;
  const [session, setSession] = useState<PersonalitySession | null>(navSession);
  const [responses, setResponses] = useState<Record<string, number>>(navSession?.responses || {});
  const [loading, setLoading] = useState<boolean>(!navSession);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!sessionId || navSession) return;
    setLoading(true);
    apiRequest<PersonalitySession>(`/personality/${sessionId}`)
      .then((data) => {
        if (data.status === "completed") {
          navigate(`/personality/report/${sessionId}`, { replace: true });
          return;
        }
        setSession(data);
        setResponses(data.responses || {});
      })
      .catch((err) => {
        pushToast(err instanceof ApiError ? err.message : "Could not load personality session", "error");
      })
      .finally(() => setLoading(false));
  }, [sessionId, navSession, navigate, pushToast]);

  if (loading) {
    return (
      <DashboardLayout>
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          Loading personality reflection inventory...
        </div>
      </DashboardLayout>
    );
  }

  if (!session) {
    return (
      <DashboardLayout>
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center space-y-3">
          <p className="text-sm text-slate-600">Personality session not found. Start a reflection inventory from Assessments.</p>
          <button
            type="button"
            onClick={() => navigate("/assessments")}
            className="rounded-lg bg-blue-700 px-4 py-2 text-sm font-semibold text-white"
          >
            Go to Assessments
          </button>
        </div>
      </DashboardLayout>
    );
  }

  const totalItems = session.items.length;
  const answeredCount = Object.keys(responses).length;
  const progressPct = Math.round((answeredCount / totalItems) * 100);

  const handleSelect = async (itemId: string, likertValue: number) => {
    setResponses((prev) => ({ ...prev, [itemId]: likertValue }));
    try {
      await apiRequest(`/personality/${sessionId}/responses`, {
        method: "PUT",
        body: JSON.stringify({ item_id: itemId, likert_value: likertValue }),
      });
    } catch (err) {
      pushToast(err instanceof ApiError ? err.message : "Could not save response", "error");
    }
  };

  const handleSubmit = async () => {
    if (answeredCount < totalItems) {
      pushToast(`Please rate all ${totalItems} statements (${answeredCount}/${totalItems} completed).`, "error");
      return;
    }
    setSubmitting(true);
    try {
      const profile = await apiRequest<PersonalityProfile>(`/personality/${sessionId}/submit`, { method: "POST" });
      navigate(`/personality/report/${sessionId}`, { state: { profile }, replace: true });
    } catch (err) {
      pushToast(err instanceof ApiError ? err.message : "Submission failed", "error");
      setSubmitting(false);
    }
  };

  return (
    <DashboardLayout>
      <div className="max-w-4xl space-y-6">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h1 className="text-xl font-bold text-slate-900">{session.title}</h1>
              <p className="text-sm text-slate-600">{session.description}</p>
            </div>
            <span className="font-mono text-xs font-semibold text-blue-700">
              {answeredCount}/{totalItems} Rated ({progressPct}%)
            </span>
          </div>
          <div className="h-2 w-full rounded-full bg-slate-100 overflow-hidden">
            <div className="h-full bg-blue-700 transition-all" style={{ width: `${progressPct}%` }} />
          </div>
          <div className="flex items-start gap-2 rounded-lg border border-blue-200 bg-blue-50/70 p-3 text-xs text-blue-950">
            <Info className="h-4 w-4 text-blue-700 shrink-0 mt-0.5" />
            <span>{session.disclaimer}</span>
          </div>
        </div>

        <div className="space-y-4">
          {session.items.map((item, idx) => {
            const current = responses[item.item_id];
            return (
              <div key={item.item_id} className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4">
                <div className="flex items-start justify-between gap-3">
                  <p className="text-sm font-medium text-slate-900 leading-relaxed">
                    <span className="mr-2 font-mono text-xs text-slate-400">{String(idx + 1).padStart(2, "0")}.</span>
                    {item.statement}
                  </p>
                  <span className="shrink-0 rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                    {item.trait}
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
                  {LIKERT_OPTIONS.map((opt) => {
                    const selected = current === opt.val;
                    return (
                      <button
                        key={opt.val}
                        type="button"
                        onClick={() => handleSelect(item.item_id, opt.val)}
                        className={`rounded-lg border px-2.5 py-2 text-xs font-medium transition-colors ${
                          selected
                            ? "border-blue-700 bg-blue-700 text-white"
                            : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                        }`}
                      >
                        {opt.label}
                      </button>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </div>

        <div className="flex justify-end pb-8">
          <button
            type="button"
            disabled={submitting}
            onClick={handleSubmit}
            className="rounded-lg bg-blue-700 px-6 py-3 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
          >
            {submitting ? "Generating Profile..." : "Generate Personality Profile"}
          </button>
        </div>
      </div>
    </DashboardLayout>
  );
}
