import { useParams, Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertTriangle, CheckCircle2, Download, ShieldCheck, XCircle, MinusCircle } from "lucide-react";
import { DashboardLayout } from "../layouts/DashboardLayout";
import { apiRequest, downloadPdfReport } from "../services/api";
import type { ExamResult } from "../types";

export function ExamResultPage() {
  const { sessionId = "" } = useParams();
  const { data: result, isLoading } = useQuery({
    queryKey: ["exam-result", sessionId],
    queryFn: () => apiRequest<ExamResult>(`/exams/${sessionId}/result`),
    enabled: Boolean(sessionId),
  });

  if (isLoading || !result) {
    return (
      <DashboardLayout>
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Loading examination results...
        </div>
      </DashboardLayout>
    );
  }

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-6 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <span className="text-xs font-semibold uppercase tracking-wider text-blue-700">Official Result Scorecard</span>
            <h1 className="mt-1 text-xl font-bold text-slate-900">{result.assessment_title}</h1>
            <p className="text-xs text-slate-500 mt-0.5 capitalize">
              Mode: {result.exam_mode} · Submitted {new Date(result.submitted_at).toLocaleString()}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-700 capitalize">
              <ShieldCheck className="h-4 w-4 text-blue-700" />
              Review: {result.review_status} (Risk {result.proctoring_risk_score})
            </span>
            <button
              type="button"
              onClick={() => downloadPdfReport(`/exams/${sessionId}/result/pdf`, `quizverse_result_${sessionId}.pdf`)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              <Download className="h-3.5 w-3.5" />
              Export PDF Report
            </button>
          </div>
        </div>

        {(result.submit_reason === "tab_switch_violation" ||
          result.submit_reason === "camera_malpractice_limit_exceeded" ||
          result.submit_reason === "background_audio_violation" ||
          result.submit_reason === "fullscreen_limit_exceeded" ||
          result.submit_reason === "high_risk_threshold_exceeded") && (
          <div className="flex items-start gap-3 rounded-xl border border-rose-300 bg-rose-50 p-4 text-sm text-rose-900">
            <AlertTriangle className="h-5 w-5 text-rose-700 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">Examination Terminated &amp; Auto-Submitted</p>
              <p className="text-xs text-rose-800 mt-0.5">
                {result.submit_reason === "tab_switch_violation"
                  ? "This session was ended and auto-submitted immediately because a browser tab switch was detected."
                  : result.submit_reason === "background_audio_violation"
                    ? "This session was cancelled and auto-submitted because background voice/sound was detected again after an audio warning."
                    : result.submit_reason === "fullscreen_limit_exceeded"
                      ? "This session was ended and auto-submitted after exceeding the allowed fullscreen exit limit."
                      : result.submit_reason === "camera_malpractice_limit_exceeded"
                        ? "This session was cancelled and auto-submitted after exceeding the maximum allowed camera malpractice warnings."
                        : "This session was auto-submitted due to exceeding the proctoring risk threshold."}
              </p>
            </div>
          </div>
        )}

        {/* Metrics Grid */}
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
          {[
            { label: "Accuracy", value: `${result.accuracy_pct}%` },
            { label: "Difficulty Weighted", value: `${result.weighted_score_pct}%` },
            { label: "Correct Answers", value: `${result.correct_count} / ${result.total_questions}` },
            { label: "Incorrect / Skipped", value: `${result.incorrect_count} / ${result.unanswered_count}` },
            { label: "Time Taken", value: `${result.time_taken_sec}s (${result.avg_time_per_question_sec}s/Q)` },
          ].map((m) => (
            <div key={m.label} className="rounded-xl border border-slate-200 bg-white p-4">
              <p className="text-xs font-medium text-slate-500">{m.label}</p>
              <p className="mt-1.5 font-mono text-lg font-bold text-slate-900 tabular-nums">{m.value}</p>
            </div>
          ))}
        </div>

        {/* Charts */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="text-sm font-semibold text-slate-900">Topic Accuracy Breakdown</h2>
            <div className="mt-4 h-60">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={result.category_breakdown}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#475569" }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "#64748b" }} />
                  <Tooltip />
                  <Bar dataKey="accuracy_pct" name="Accuracy %" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="text-sm font-semibold text-slate-900">Difficulty Tier Performance</h2>
            <div className="mt-4 h-60">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={result.difficulty_breakdown}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#475569" }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "#64748b" }} />
                  <Tooltip />
                  <Bar dataKey="accuracy_pct" name="Accuracy %" fill="#059669" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        {/* Insights */}
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-2">
            <h3 className="text-sm font-semibold text-emerald-800">Strong Topics</h3>
            {result.strengths.length === 0 ? (
              <p className="text-xs text-slate-500">Keep practicing to reach 70%+ topic mastery.</p>
            ) : (
              <ul className="list-disc pl-4 text-xs text-slate-700 space-y-1">
                {result.strengths.map((s) => <li key={s}>{s}</li>)}
              </ul>
            )}
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-2">
            <h3 className="text-sm font-semibold text-amber-800">Focus Areas</h3>
            {result.weaknesses.length === 0 ? (
              <p className="text-xs text-slate-500">No topics fell below 55% accuracy.</p>
            ) : (
              <ul className="list-disc pl-4 text-xs text-slate-700 space-y-1">
                {result.weaknesses.map((w) => <li key={w}>{w}</li>)}
              </ul>
            )}
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-2">
            <h3 className="text-sm font-semibold text-slate-900">Actionable Next Steps</h3>
            <ul className="list-disc pl-4 text-xs text-slate-600 space-y-1">
              {result.improvement_suggestions.map((sug) => <li key={sug}>{sug}</li>)}
            </ul>
          </div>
        </div>

        {/* Detailed Question Breakdown */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900">Item-by-Item Review</h2>
            <Link to="/assessments" className="text-xs font-semibold text-blue-700 hover:underline">Take Another Assessment</Link>
          </div>
          <div className="divide-y divide-slate-100">
            {result.question_breakdown.map((q, idx) => (
              <div key={q.question_id} className="py-4 space-y-2">
                <div className="flex items-start justify-between gap-4">
                  <p className="text-sm font-medium text-slate-900">
                    <span className="mr-2 font-mono text-xs text-slate-400">#{idx + 1}</span>
                    {q.statement}
                  </p>
                  <span className="shrink-0">
                    {q.is_unanswered ? (
                      <span className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
                        <MinusCircle className="h-3.5 w-3.5" /> Unanswered
                      </span>
                    ) : q.is_correct ? (
                      <span className="inline-flex items-center gap-1 rounded-md bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700">
                        <CheckCircle2 className="h-3.5 w-3.5" /> Correct
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded-md bg-rose-50 px-2 py-0.5 text-xs font-medium text-rose-700">
                        <XCircle className="h-3.5 w-3.5" /> Incorrect
                      </span>
                    )}
                  </span>
                </div>
                <div className="flex flex-wrap gap-4 text-xs text-slate-600">
                  <span>Your answer: <strong className="font-mono">{Array.isArray(q.user_answer) ? q.user_answer.join(", ") : String(q.user_answer ?? "—")}</strong></span>
                  {result.show_explanations && (
                    <span>Correct key: <strong className="font-mono text-emerald-700">{Array.isArray(q.correct_answer) ? q.correct_answer.join(", ") : String(q.correct_answer ?? "—")}</strong></span>
                  )}
                  <span className="text-slate-400 capitalize">{q.subcategory} · {q.difficulty} · {q.time_spent_sec}s</span>
                </div>
                {result.show_explanations && q.explanation && (
                  <p className="rounded-lg bg-slate-50 border border-slate-100 p-3 text-xs text-slate-600">
                    {q.explanation}
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
