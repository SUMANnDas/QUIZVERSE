import React, { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Copy, Link2, Search, Share2, Trash2, X } from "lucide-react";
import { useToast } from "../context/ToastContext";
import { ApiError, apiRequest } from "../services/api";
import type { CatalogMetadata, SharePickerQuestion, ShareRecord } from "../types";

export interface SharePrefill {
  target_kind: "assessment_template" | "custom_exam" | "question_set" | "personality";
  title: string;
  description?: string;
  assessment_id?: string;
  personality_type?: string;
  scale_points?: 5 | 7;
  category?: "general_knowledge" | "iq_reasoning" | "personality";
  subcategory?: string | null;
  subcategories?: string[];
  difficulty?: string;
  question_count?: number;
  duration_minutes?: number;
  exam_mode?: "standard" | "adaptive" | "practice";
}

interface ShareExamModalProps {
  open: boolean;
  onClose: () => void;
  prefill?: SharePrefill | null;
}

export function ShareExamModal({ open, onClose, prefill }: ShareExamModalProps) {
  const { pushToast } = useToast();
  const queryClient = useQueryClient();

  const [mode, setMode] = useState<"quick" | "pick_questions" | "manage">(
    prefill ? "quick" : "pick_questions"
  );
  const [title, setTitle] = useState(prefill?.title || "Candidate Evaluation Link");
  const [description, setDescription] = useState(prefill?.description || "");
  const [category, setCategory] = useState<"general_knowledge" | "iq_reasoning">(
    prefill?.category === "iq_reasoning" ? "iq_reasoning" : "general_knowledge"
  );
  const [subcategory, setSubcategory] = useState<string>(prefill?.subcategory || "");
  const [difficulty, setDifficulty] = useState(prefill?.difficulty || "mixed");
  const [questionCount, setQuestionCount] = useState(prefill?.question_count || 10);
  const [durationMinutes, setDurationMinutes] = useState(prefill?.duration_minutes || 15);
  const [examMode, setExamMode] = useState<"standard" | "adaptive" | "practice">(prefill?.exam_mode || "standard");
  const [maxAttempts, setMaxAttempts] = useState<string>("");
  const [expiresInDays, setExpiresInDays] = useState<number>(30);

  // Question picker state
  const [pickerSearch, setPickerSearch] = useState("");
  const [pickerSubcat, setPickerSubcat] = useState("");
  const [selectedQuestionIds, setSelectedQuestionIds] = useState<string[]>([]);
  const [createdShare, setCreatedShare] = useState<ShareRecord | null>(null);
  const [copiedCode, setCopiedCode] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setCreatedShare(null);
    if (prefill) {
      setMode("quick");
      setTitle(prefill.title);
      setDescription(prefill.description || "");
      if (prefill.category === "iq_reasoning" || prefill.category === "general_knowledge") {
        setCategory(prefill.category);
      }
      setSubcategory(prefill.subcategory || "");
      setDifficulty(prefill.difficulty || "mixed");
      setQuestionCount(prefill.question_count || 10);
      setDurationMinutes(prefill.duration_minutes || 15);
      setExamMode(prefill.exam_mode || "standard");
    } else {
      setMode("pick_questions");
      setTitle("Custom Candidate Question Set");
      setDescription("");
    }
  }, [open, prefill]);

  const { data: catalog } = useQuery({
    queryKey: ["catalog"],
    queryFn: () => apiRequest<CatalogMetadata>("/assessments/catalog", { skipAuth: true }),
    enabled: open,
  });

  const { data: pickerData } = useQuery({
    queryKey: ["share-question-picker", category, pickerSubcat, pickerSearch],
    queryFn: () => {
      const qs = new URLSearchParams({ category, page_size: "25" });
      if (pickerSubcat) qs.set("subcategory", pickerSubcat);
      if (pickerSearch.trim()) qs.set("search", pickerSearch.trim());
      return apiRequest<{ items: SharePickerQuestion[]; total: number }>(`/shares/questions/picker?${qs.toString()}`);
    },
    enabled: open && mode === "pick_questions",
  });

  const { data: myShares = [] } = useQuery({
    queryKey: ["my-shares"],
    queryFn: () => apiRequest<ShareRecord[]>("/shares/mine"),
    enabled: open,
  });

  const createMut = useMutation({
    mutationFn: () => {
      const targetKind =
        mode === "pick_questions"
          ? "question_set"
          : prefill?.target_kind || "custom_exam";

      if (targetKind === "question_set" && selectedQuestionIds.length === 0) {
        throw new Error("Select at least 1 question from the list below to share.");
      }

      return apiRequest<ShareRecord>("/shares/", {
        method: "POST",
        body: JSON.stringify({
          title: title.trim() || "Shared Assessment",
          description: description.trim() || undefined,
          target_kind: targetKind,
          assessment_id: targetKind === "assessment_template" ? prefill?.assessment_id : undefined,
          personality_type: targetKind === "personality" ? prefill?.personality_type : undefined,
          scale_points: prefill?.scale_points || 7,
          question_ids: targetKind === "question_set" ? selectedQuestionIds : [],
          category: targetKind === "personality" ? "personality" : category,
          subcategory: subcategory || undefined,
          subcategories: prefill?.subcategories || [],
          difficulty,
          question_count: targetKind === "question_set" ? selectedQuestionIds.length : questionCount,
          duration_minutes: durationMinutes,
          exam_mode: examMode,
          expires_in_days: expiresInDays,
          max_attempts: maxAttempts ? Number(maxAttempts) : undefined,
        }),
      });
    },
    onSuccess: async (share) => {
      setCreatedShare(share);
      const url = `${window.location.origin}${share.share_path}`;
      await navigator.clipboard.writeText(url).catch(() => {});
      pushToast("Candidate examination link created and copied to clipboard.", "success");
      queryClient.invalidateQueries({ queryKey: ["my-shares"] });
    },
    onError: (err) => {
      pushToast(err instanceof ApiError || err instanceof Error ? err.message : "Could not generate link", "error");
    },
  });

  const revokeMut = useMutation({
    mutationFn: (code: string) => apiRequest(`/shares/${code}`, { method: "DELETE" }),
    onSuccess: () => {
      pushToast("Share link revoked", "success");
      queryClient.invalidateQueries({ queryKey: ["my-shares"] });
    },
  });

  if (!open) return null;

  const copyShareUrl = async (path: string, code: string) => {
    const full = `${window.location.origin}${path}`;
    await navigator.clipboard.writeText(full).catch(() => {});
    setCopiedCode(code);
    pushToast("Exam invitation link copied to clipboard", "success");
    window.setTimeout(() => setCopiedCode(null), 2000);
  };

  const toggleQuestion = (id: string) => {
    setSelectedQuestionIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 50 ? [...prev, id] : prev
    );
  };

  const subList =
    category === "general_knowledge"
      ? catalog?.general_knowledge_subcategories || []
      : catalog?.iq_reasoning_subcategories || [];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 p-4 overflow-y-auto">
      <div className="w-full max-w-2xl rounded-2xl border border-slate-200 bg-white shadow-2xl overflow-hidden my-8">
        <div className="flex items-center justify-between border-b border-slate-800 bg-slate-950 px-6 py-4 text-white">
          <div className="flex items-center gap-2.5">
            <Share2 className="h-5 w-5 text-blue-400" />
            <div>
              <h2 className="text-base font-bold">Share Examination &amp; Question Link</h2>
              <p className="text-xs text-slate-300">Generate a secure candidate invitation URL (answer keys stay private on server)</p>
            </div>
          </div>
          <button type="button" onClick={onClose} className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white">
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Modal Tabs */}
        <div className="flex gap-1 border-b border-slate-200 bg-slate-50 px-6 py-2.5 text-xs">
          {prefill && (
            <button
              type="button"
              onClick={() => setMode("quick")}
              className={`rounded-lg px-3 py-1.5 font-semibold ${
                mode === "quick" ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-200"
              }`}
            >
              Share Selected Assessment
            </button>
          )}
          <button
            type="button"
            onClick={() => setMode("pick_questions")}
            className={`rounded-lg px-3 py-1.5 font-semibold ${
              mode === "pick_questions" ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-200"
            }`}
          >
            Pick Specific Questions ({selectedQuestionIds.length})
          </button>
          <button
            type="button"
            onClick={() => setMode("manage")}
            className={`rounded-lg px-3 py-1.5 font-semibold ${
              mode === "manage" ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-200"
            }`}
          >
            Manage Active Links ({myShares.filter((s) => s.is_active).length})
          </button>
        </div>

        <div className="p-6 space-y-5 max-h-[75vh] overflow-y-auto">
          {createdShare && (
            <div className="rounded-xl border-2 border-emerald-300 bg-emerald-50 p-4 space-y-2">
              <p className="text-xs font-bold uppercase tracking-wider text-emerald-900">Candidate Invite Link Ready</p>
              <div className="flex items-center gap-2">
                <input
                  readOnly
                  value={`${window.location.origin}${createdShare.share_path}`}
                  className="flex-1 rounded-lg border border-emerald-300 bg-white px-3 py-2 font-mono text-xs text-slate-900"
                />
                <button
                  type="button"
                  onClick={() => copyShareUrl(createdShare.share_path, createdShare.share_code)}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
                >
                  {copiedCode === createdShare.share_code ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                  Copy URL
                </button>
              </div>
            </div>
          )}

          {mode !== "manage" ? (
            <form
              onSubmit={(e: React.FormEvent) => {
                e.preventDefault();
                createMut.mutate();
              }}
              className="space-y-4"
            >
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Invitation Title</label>
                <input
                  required
                  minLength={3}
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              {mode === "pick_questions" && (
                <div className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-4">
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                    <select
                      value={category}
                      onChange={(e) => {
                        setCategory(e.target.value as "general_knowledge" | "iq_reasoning");
                        setPickerSubcat("");
                      }}
                      className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs"
                    >
                      <option value="general_knowledge">General Knowledge</option>
                      <option value="iq_reasoning">IQ &amp; Logical Reasoning</option>
                    </select>
                    <select
                      value={pickerSubcat}
                      onChange={(e) => setPickerSubcat(e.target.value)}
                      className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs"
                    >
                      <option value="">All Topics</option>
                      {subList.map((s) => (
                        <option key={s} value={s}>{s}</option>
                      ))}
                    </select>
                    <div className="relative">
                      <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-slate-400" />
                      <input
                        value={pickerSearch}
                        onChange={(e) => setPickerSearch(e.target.value)}
                        placeholder="Search questions..."
                        className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-8 pr-2.5 text-xs"
                      />
                    </div>
                  </div>

                  <div className="max-h-52 overflow-y-auto divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white">
                    {(pickerData?.items || []).map((q) => {
                      const checked = selectedQuestionIds.includes(q.id);
                      return (
                        <label key={q.id} className="flex items-start gap-2.5 p-2.5 text-xs cursor-pointer hover:bg-slate-50">
                          <input
                            type="checkbox"
                            checked={checked}
                            onChange={() => toggleQuestion(q.id)}
                            className="mt-0.5 h-4 w-4 rounded border-slate-300 text-blue-700"
                          />
                          <div className="min-w-0 flex-1">
                            <p className="font-medium text-slate-900 line-clamp-2">{q.statement}</p>
                            <p className="text-[11px] text-slate-500 mt-0.5 capitalize">
                              {q.subcategory} · {q.difficulty} · {q.question_type.replace(/_/g, " ")}
                            </p>
                          </div>
                        </label>
                      );
                    })}
                    {(pickerData?.items || []).length === 0 && (
                      <p className="p-4 text-center text-xs text-slate-400">No questions match your search.</p>
                    )}
                  </div>
                </div>
              )}

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 text-xs">
                {prefill?.target_kind !== "personality" && (
                  <div>
                    <label className="block font-semibold text-slate-700 mb-1">Time Limit (min)</label>
                    <input
                      type="number"
                      min={2}
                      max={180}
                      value={durationMinutes}
                      onChange={(e) => setDurationMinutes(Number(e.target.value))}
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono"
                    />
                  </div>
                )}
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Expires In (days)</label>
                  <input
                    type="number"
                    min={1}
                    max={365}
                    value={expiresInDays}
                    onChange={(e) => setExpiresInDays(Number(e.target.value))}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Max Attempts (optional)</label>
                  <input
                    type="number"
                    min={1}
                    max={5000}
                    placeholder="Unlimited"
                    value={maxAttempts}
                    onChange={(e) => setMaxAttempts(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono"
                  />
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={onClose} className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700">
                  Close
                </button>
                <button
                  type="submit"
                  disabled={createMut.isPending}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-5 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
                >
                  <Link2 className="h-3.5 w-3.5" />
                  {createMut.isPending ? "Generating Link..." : "Generate Shareable Link"}
                </button>
              </div>
            </form>
          ) : (
            <div className="space-y-3">
              {myShares.length === 0 ? (
                <p className="py-6 text-center text-xs text-slate-500">No shared links generated yet.</p>
              ) : (
                myShares.map((s) => (
                  <div key={s.id} className="flex items-center justify-between gap-3 rounded-xl border border-slate-200 p-3.5 text-xs">
                    <div className="min-w-0">
                      <p className="font-semibold text-slate-900 truncate">{s.title}</p>
                      <p className="text-slate-500 mt-0.5 capitalize">
                        {s.target_kind.replace(/_/g, " ")} · {s.question_count} Qs · Attempts: {s.attempts_count}
                        {s.max_attempts ? `/${s.max_attempts}` : ""} · {s.is_active ? "Active" : "Revoked"}
                      </p>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      {s.is_active && (
                        <>
                          <button
                            type="button"
                            onClick={() => copyShareUrl(s.share_path, s.share_code)}
                            className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-3 py-1.5 font-semibold text-white hover:bg-slate-800"
                          >
                            <Copy className="h-3 w-3" />
                            Copy
                          </button>
                          <button
                            type="button"
                            onClick={() => revokeMut.mutate(s.share_code)}
                            className="rounded-lg border border-rose-200 bg-rose-50 p-1.5 text-rose-700 hover:bg-rose-100"
                            title="Revoke link"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
