import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Eye, Pencil, Plus, RefreshCw, Trash2, Upload, X } from "lucide-react";
import { DashboardLayout } from "../layouts/DashboardLayout";
import { useToast } from "../context/ToastContext";
import { ApiError, apiRequest, getAccessToken } from "../services/api";
import type { CatalogMetadata, QuestionAdmin } from "../types";

export function AdminQuestionsPage() {
  const { pushToast } = useToast();
  const queryClient = useQueryClient();

  const [categoryFilter, setCategoryFilter] = useState("");
  const [difficultyFilter, setDifficultyFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);

  const [createOpen, setCreateOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [importOpen, setImportOpen] = useState(false);
  const [previewQ, setPreviewQ] = useState<QuestionAdmin | null>(null);

  // Create Form State
  const [statement, setStatement] = useState("");
  const [category, setCategory] = useState<"general_knowledge" | "iq_reasoning">("general_knowledge");
  const [subcategory, setSubcategory] = useState("Science");
  const [difficulty, setDifficulty] = useState("medium");
  const [questionType, setQuestionType] = useState("single_choice");
  const [optA, setOptA] = useState("");
  const [optB, setOptB] = useState("");
  const [optC, setOptC] = useState("");
  const [optD, setOptD] = useState("");
  const [correctAnswer, setCorrectAnswer] = useState("a");
  const [explanation, setExplanation] = useState("");
  const [uploadFile, setUploadFile] = useState<File | null>(null);

  const { data: catalog } = useQuery({
    queryKey: ["catalog"],
    queryFn: () => apiRequest<CatalogMetadata>("/assessments/catalog", { skipAuth: true }),
  });

  const { data: qData } = useQuery({
    queryKey: ["admin-questions", categoryFilter, difficultyFilter, statusFilter, search, page],
    queryFn: () => {
      const qs = new URLSearchParams({ page: String(page), page_size: "15" });
      if (categoryFilter) qs.set("category", categoryFilter);
      if (difficultyFilter) qs.set("difficulty", difficultyFilter);
      if (statusFilter) qs.set("validation_status", statusFilter);
      if (search) qs.set("search", search);
      return apiRequest<{ items: QuestionAdmin[]; total: number; total_pages: number }>(`/admin/questions?${qs.toString()}`);
    },
  });

  const openEditModal = (q: QuestionAdmin) => {
    setEditingId(q.id);
    setStatement(q.statement);
    setCategory(q.category);
    setSubcategory(q.subcategory);
    setDifficulty(q.difficulty);
    setQuestionType(q.question_type);
    const byId = Object.fromEntries(q.options.map((o) => [o.id, o.text]));
    setOptA(byId.a || "");
    setOptB(byId.b || "");
    setOptC(byId.c || "");
    setOptD(byId.d || "");
    setCorrectAnswer(Array.isArray(q.correct_answer) ? q.correct_answer.join(",") : String(q.correct_answer));
    setExplanation(q.explanation);
    setCreateOpen(true);
  };

  const openCreateModal = () => {
    setEditingId(null);
    setStatement("");
    setOptA("");
    setOptB("");
    setOptC("");
    setOptD("");
    setCorrectAnswer("a");
    setExplanation("");
    setCreateOpen(true);
  };

  const createMut = useMutation({
    mutationFn: () => {
      const options =
        questionType === "numerical" || questionType === "sequence" || questionType === "true_false"
          ? []
          : [
              { id: "a", text: optA },
              { id: "b", text: optB },
              { id: "c", text: optC },
              { id: "d", text: optD },
            ].filter((o) => o.text.trim());
      const ans: unknown =
        questionType === "multiple_select"
          ? correctAnswer.split(",").map((s) => s.trim())
          : questionType === "numerical"
            ? Number(correctAnswer)
            : correctAnswer.trim();
      const payload = {
        statement,
        category,
        subcategory,
        difficulty,
        question_type: questionType,
        options,
        correct_answer: ans,
        explanation,
        validation_status: "verified",
      };
      if (editingId) {
        return apiRequest(`/admin/questions/${editingId}`, { method: "PUT", body: JSON.stringify(payload) });
      }
      return apiRequest("/admin/questions", { method: "POST", body: JSON.stringify(payload) });
    },
    onSuccess: () => {
      pushToast(editingId ? "Question updated" : "Question added to bank", "success");
      setCreateOpen(false);
      setEditingId(null);
      setStatement("");
      setExplanation("");
      queryClient.invalidateQueries({ queryKey: ["admin-questions"] });
    },
    onError: (err) => pushToast(err instanceof ApiError ? err.message : "Failed to save question", "error"),
  });

  const validateMut = useMutation({
    mutationFn: ({ id, status }: { id: string; status: "verified" | "rejected" }) =>
      apiRequest(`/admin/questions/${id}/validate`, {
        method: "PATCH",
        body: JSON.stringify({ validation_status: status }),
      }),
    onSuccess: () => {
      pushToast("Validation status updated", "success");
      queryClient.invalidateQueries({ queryKey: ["admin-questions"] });
    },
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => apiRequest(`/admin/questions/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      pushToast("Question deleted", "success");
      queryClient.invalidateQueries({ queryKey: ["admin-questions"] });
    },
  });

  const syncMut = useMutation({
    mutationFn: (provider: "opentdb" | "curated_dataset") =>
      apiRequest<{ imported_count: number; duplicate_count: number }>("/admin/questions/sync", {
        method: "POST",
        body: JSON.stringify({ provider, amount: 10, category: "general_knowledge" }),
      }),
    onSuccess: (res) => {
      pushToast(`Synced ${res.imported_count} new (${res.duplicate_count} duplicates skipped)`, "success");
      queryClient.invalidateQueries({ queryKey: ["admin-questions"] });
    },
    onError: (err) => pushToast(err instanceof ApiError ? err.message : "Sync failed", "error"),
  });

  const handleFileImport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadFile) return;
    const fd = new FormData();
    fd.append("file", uploadFile);
    try {
      const res = await fetch("/api/v1/admin/questions/import", {
        method: "POST",
        headers: { Authorization: `Bearer ${getAccessToken() || ""}` },
        body: fd,
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.detail || "Import failed");
      pushToast(`Imported ${json.imported_count}, duplicates ${json.duplicate_count}, rejected ${json.rejected_count}`, "success");
      setImportOpen(false);
      queryClient.invalidateQueries({ queryKey: ["admin-questions"] });
    } catch (err) {
      pushToast(err instanceof Error ? err.message : "Upload failed", "error");
    }
  };

  return (
    <DashboardLayout variant="admin">
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold text-slate-900">Question Bank Management</h1>
            <p className="text-sm text-slate-600">Create, validate, import CSV/JSON datasets, and sync external sources ({qData?.total ?? 0} total).</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => syncMut.mutate("opentdb")}
              disabled={syncMut.isPending}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Sync OpenTDB / Fallback
            </button>
            <button
              type="button"
              onClick={() => setImportOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Upload className="h-3.5 w-3.5" />
              Import CSV / JSON
            </button>
            <button
              type="button"
              onClick={openCreateModal}
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-700 px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-800"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Question
            </button>
          </div>
        </div>

        {/* Filters */}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-4 rounded-xl border border-slate-200 bg-white p-4">
          <input
            value={search}
            onChange={(e) => { setSearch(e.target.value); setPage(1); }}
            placeholder="Search question statement..."
            className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
          />
          <select value={categoryFilter} onChange={(e) => { setCategoryFilter(e.target.value); setPage(1); }} className="rounded-lg border border-slate-300 px-3 py-2 text-xs bg-white">
            <option value="">All Categories</option>
            <option value="general_knowledge">General Knowledge</option>
            <option value="iq_reasoning">IQ &amp; Logical Reasoning</option>
          </select>
          <select value={difficultyFilter} onChange={(e) => { setDifficultyFilter(e.target.value); setPage(1); }} className="rounded-lg border border-slate-300 px-3 py-2 text-xs bg-white">
            <option value="">All Difficulties</option>
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </select>
          <select value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }} className="rounded-lg border border-slate-300 px-3 py-2 text-xs bg-white">
            <option value="">All Validation States</option>
            <option value="verified">Verified</option>
            <option value="pending_review">Pending Review</option>
            <option value="rejected">Rejected</option>
          </select>
        </div>

        {/* Table */}
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Statement</th>
                <th className="px-4 py-3">Subcategory</th>
                <th className="px-4 py-3">Difficulty</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(qData?.items || []).map((q) => (
                <tr key={q.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3 font-medium text-slate-900 max-w-sm truncate">{q.statement}</td>
                  <td className="px-4 py-3 text-slate-600">{q.subcategory}</td>
                  <td className="px-4 py-3 capitalize text-slate-600">{q.difficulty}</td>
                  <td className="px-4 py-3 capitalize text-slate-600">{q.question_type.replace(/_/g, " ")}</td>
                  <td className="px-4 py-3">
                    <span className={`rounded px-2 py-0.5 font-medium capitalize ${
                      q.validation_status === "verified" ? "bg-emerald-50 text-emerald-700" :
                      q.validation_status === "pending_review" ? "bg-amber-50 text-amber-800" : "bg-rose-50 text-rose-700"
                    }`}>
                      {q.validation_status.replace(/_/g, " ")}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right space-x-2 whitespace-nowrap">
                    <button onClick={() => setPreviewQ(q)} title="Preview" className="text-slate-600 hover:text-blue-700"><Eye className="inline h-4 w-4" /></button>
                    <button onClick={() => openEditModal(q)} title="Edit" className="text-slate-600 hover:text-blue-700"><Pencil className="inline h-4 w-4" /></button>
                    {q.validation_status !== "verified" && (
                      <button onClick={() => validateMut.mutate({ id: q.id, status: "verified" })} title="Verify" className="text-emerald-600 hover:text-emerald-800"><Check className="inline h-4 w-4" /></button>
                    )}
                    <button onClick={() => deleteMut.mutate(q.id)} title="Delete" className="text-rose-500 hover:text-rose-700"><Trash2 className="inline h-4 w-4" /></button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        <div className="flex items-center justify-between text-xs text-slate-500">
          <span>Page {page} of {qData?.total_pages || 1}</span>
          <div className="space-x-2">
            <button disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="rounded border border-slate-300 bg-white px-3 py-1 disabled:opacity-40">Previous</button>
            <button disabled={page >= (qData?.total_pages || 1)} onClick={() => setPage((p) => p + 1)} className="rounded border border-slate-300 bg-white px-3 py-1 disabled:opacity-40">Next</button>
          </div>
        </div>
      </div>

      {/* Create Question Modal */}
      {createOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 overflow-y-auto">
          <div className="w-full max-w-xl rounded-2xl bg-white p-6 shadow-xl space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h2 className="text-base font-bold text-slate-900">{editingId ? "Edit Question" : "Create Question"}</h2>
              <button onClick={() => setCreateOpen(false)}><X className="h-4 w-4 text-slate-400" /></button>
            </div>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <select value={category} onChange={(e) => setCategory(e.target.value as "general_knowledge" | "iq_reasoning")} className="rounded-lg border border-slate-300 px-3 py-2">
                <option value="general_knowledge">General Knowledge</option>
                <option value="iq_reasoning">IQ &amp; Reasoning</option>
              </select>
              <select value={subcategory} onChange={(e) => setSubcategory(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2">
                {(category === "general_knowledge" ? catalog?.general_knowledge_subcategories : catalog?.iq_reasoning_subcategories)?.map((s) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
              <select value={difficulty} onChange={(e) => setDifficulty(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2">
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </select>
              <select value={questionType} onChange={(e) => setQuestionType(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2">
                <option value="single_choice">Single Choice</option>
                <option value="multiple_select">Multiple Select</option>
                <option value="true_false">True / False</option>
                <option value="numerical">Numerical</option>
                <option value="sequence">Sequence</option>
                <option value="logical_puzzle">Logical Puzzle</option>
              </select>
            </div>
            <textarea rows={2} placeholder="Question statement" value={statement} onChange={(e) => setStatement(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            {!["numerical", "sequence", "true_false"].includes(questionType) && (
              <div className="grid grid-cols-2 gap-2 text-xs">
                <input placeholder="Option a" value={optA} onChange={(e) => setOptA(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2" />
                <input placeholder="Option b" value={optB} onChange={(e) => setOptB(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2" />
                <input placeholder="Option c" value={optC} onChange={(e) => setOptC(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2" />
                <input placeholder="Option d" value={optD} onChange={(e) => setOptD(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2" />
              </div>
            )}
            <input
              placeholder={questionType === "multiple_select" ? "Correct answer ids (e.g. a,c)" : "Correct answer (e.g. a, true, or 42)"}
              value={correctAnswer}
              onChange={(e) => setCorrectAnswer(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono"
            />
            <textarea rows={2} placeholder="Explanation / reference" value={explanation} onChange={(e) => setExplanation(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            <div className="flex justify-end gap-2">
              <button onClick={() => setCreateOpen(false)} className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-medium">Cancel</button>
              <button onClick={() => createMut.mutate()} className="rounded-lg bg-blue-700 px-4 py-2 text-xs font-semibold text-white">Save Question</button>
            </div>
          </div>
        </div>
      )}

      {/* Import CSV/JSON Modal */}
      {importOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <form onSubmit={handleFileImport} className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-bold">Bulk Import CSV or JSON</h2>
              <button type="button" onClick={() => setImportOpen(false)}><X className="h-4 w-4" /></button>
            </div>
            <input type="file" accept=".csv,.json" required onChange={(e) => setUploadFile(e.target.files?.[0] || null)} className="w-full text-xs" />
            <div className="flex justify-end gap-2">
              <button type="submit" className="rounded-lg bg-blue-700 px-4 py-2 text-xs font-semibold text-white">Upload &amp; Validate</button>
            </div>
          </form>
        </div>
      )}

      {/* Preview Modal */}
      {previewQ && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-xl space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-blue-700">{previewQ.subcategory} · {previewQ.difficulty}</span>
              <button onClick={() => setPreviewQ(null)}><X className="h-4 w-4" /></button>
            </div>
            <p className="text-sm font-semibold text-slate-900">{previewQ.statement}</p>
            {previewQ.image_data_url && <img src={previewQ.image_data_url} alt="Question graphic" className="max-h-40 rounded border" />}
            <ul className="space-y-1 text-xs text-slate-700">
              {previewQ.options.map((o) => (
                <li key={o.id} className="rounded border border-slate-100 bg-slate-50 px-3 py-1.5">
                  <strong className="font-mono uppercase">{o.id}.</strong> {o.text}
                </li>
              ))}
            </ul>
            <p className="text-xs text-emerald-700 font-mono">Key: {JSON.stringify(previewQ.correct_answer)}</p>
            <p className="text-xs text-slate-600">{previewQ.explanation}</p>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
}
