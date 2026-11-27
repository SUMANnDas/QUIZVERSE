import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { DashboardLayout } from "../layouts/DashboardLayout";
import { apiRequest } from "../services/api";

interface ExamHistoryItem {
  id: string;
  session_id: string;
  assessment_title: string;
  category: string;
  exam_mode: string;
  accuracy_pct: number;
  weighted_score_pct: number;
  review_status: string;
  submitted_at: string;
}

interface PersonalityHistoryItem {
  id: string;
  session_id: string;
  title: string;
  assessment_type: string;
  created_at: string;
}

export function AssessmentHistoryPage() {
  const [tab, setTab] = useState<"exams" | "personality">("exams");

  const { data: examData } = useQuery({
    queryKey: ["my-exam-history"],
    queryFn: () => apiRequest<{ items: ExamHistoryItem[] }>("/exams/history/me?page=1&page_size=30"),
  });

  const { data: persData } = useQuery({
    queryKey: ["my-personality-history"],
    queryFn: () => apiRequest<{ items: PersonalityHistoryItem[] }>("/personality/history/me?page=1&page_size=30"),
  });

  return (
    <DashboardLayout>
      <div className="space-y-5">
        <h1 className="text-xl font-bold text-slate-900">Assessment History</h1>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setTab("exams")}
            className={`rounded-lg px-3.5 py-1.5 text-sm font-medium ${tab === "exams" ? "bg-slate-900 text-white" : "bg-white border border-slate-200 text-slate-600"}`}
          >
            Knowledge &amp; IQ ({examData?.items.length || 0})
          </button>
          <button
            type="button"
            onClick={() => setTab("personality")}
            className={`rounded-lg px-3.5 py-1.5 text-sm font-medium ${tab === "personality" ? "bg-slate-900 text-white" : "bg-white border border-slate-200 text-slate-600"}`}
          >
            Personality Profiles ({persData?.items.length || 0})
          </button>
        </div>

        {tab === "exams" ? (
          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Assessment</th>
                  <th className="px-4 py-3">Mode</th>
                  <th className="px-4 py-3">Accuracy</th>
                  <th className="px-4 py-3">Review</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(examData?.items || []).map((r) => (
                  <tr key={r.id}>
                    <td className="px-4 py-3 font-medium text-slate-900">{r.assessment_title}</td>
                    <td className="px-4 py-3 capitalize text-slate-600">{r.exam_mode}</td>
                    <td className="px-4 py-3 font-mono font-semibold text-slate-900">{r.accuracy_pct}%</td>
                    <td className="px-4 py-3 capitalize text-slate-600">{r.review_status}</td>
                    <td className="px-4 py-3 text-xs text-slate-500">{new Date(r.submitted_at).toLocaleDateString()}</td>
                    <td className="px-4 py-3 text-right">
                      <Link to={`/results/${r.session_id}`} className="text-xs font-semibold text-blue-700 hover:underline">
                        View Report
                      </Link>
                    </td>
                  </tr>
                ))}
                {(examData?.items || []).length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-4 py-8 text-center text-xs text-slate-400">No examination history found.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Inventory</th>
                  <th className="px-4 py-3">Generated</th>
                  <th className="px-4 py-3"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(persData?.items || []).map((p) => (
                  <tr key={p.id}>
                    <td className="px-4 py-3 font-medium text-slate-900">{p.title}</td>
                    <td className="px-4 py-3 text-xs text-slate-500">{new Date(p.created_at).toLocaleDateString()}</td>
                    <td className="px-4 py-3 text-right">
                      <Link to={`/personality/report/${p.session_id}`} className="text-xs font-semibold text-blue-700 hover:underline">
                        View Profile
                      </Link>
                    </td>
                  </tr>
                ))}
                {(persData?.items || []).length === 0 && (
                  <tr>
                    <td colSpan={3} className="px-4 py-8 text-center text-xs text-slate-400">No personality profiles generated yet.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </DashboardLayout>
  );
}
