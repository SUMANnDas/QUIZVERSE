import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { DashboardLayout } from "../layouts/DashboardLayout";
import { useToast } from "../context/ToastContext";
import { ApiError, apiRequest } from "../services/api";
import type { Assessment } from "../types";

export function AdminAssessmentsPage() {
  const { pushToast } = useToast();
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingAssessment, setEditingAssessment] = useState<Assessment | null>(null);

  const [title, setTitle] = useState("");
  const [slug, setSlug] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState<"general_knowledge" | "iq_reasoning">("general_knowledge");
  const [questionCount, setQuestionCount] = useState(15);
  const [durationMinutes, setDurationMinutes] = useState(20);
  const [adaptiveEnabled, setAdaptiveEnabled] = useState(false);
  const [webcamRequired, setWebcamRequired] = useState(true);
  const [requireCameraPresence, setRequireCameraPresence] = useState(true);
  const [audioMonitoringRequired, setAudioMonitoringRequired] = useState(true);
  const [desktopOnly, setDesktopOnly] = useState(false);
  const [easyPct, setEasyPct] = useState(30);
  const [mediumPct, setMediumPct] = useState(40);
  const [hardPct, setHardPct] = useState(30);

  const { data: items = [] } = useQuery({
    queryKey: ["admin-assessments"],
    queryFn: () => apiRequest<Assessment[]>("/admin/assessments"),
  });

  const openEdit = (a: Assessment) => {
    setEditingId(a.id);
    setEditingAssessment(a);
    setTitle(a.title);
    setSlug(a.slug);
    setDescription(a.description);
    setCategory(a.category === "iq_reasoning" ? "iq_reasoning" : "general_knowledge");
    setQuestionCount(a.question_count);
    setDurationMinutes(a.duration_minutes);
    setAdaptiveEnabled(a.adaptive_enabled);
    setWebcamRequired(a.proctoring_policy.webcam_required);
    setRequireCameraPresence(
      a.proctoring_policy.require_camera_presence ?? a.proctoring_policy.webcam_required
    );
    setAudioMonitoringRequired(a.proctoring_policy.audio_monitoring_required ?? true);
    setDesktopOnly(a.proctoring_policy.desktop_only);
    setEasyPct(a.difficulty_distribution.easy);
    setMediumPct(a.difficulty_distribution.medium);
    setHardPct(a.difficulty_distribution.hard);
    setOpen(true);
  };

  const openNew = () => {
    setEditingId(null);
    setEditingAssessment(null);
    setTitle("");
    setSlug("");
    setDescription("");
    setWebcamRequired(true);
    setRequireCameraPresence(true);
    setAudioMonitoringRequired(true);
    setOpen((v) => !v);
  };

  const createMut = useMutation({
    mutationFn: () => {
      const existingPolicy = editingAssessment?.proctoring_policy;
      const body = {
        title,
        description,
        subcategories: editingAssessment?.subcategories ?? [],
        question_count: questionCount,
        duration_minutes: durationMinutes,
        adaptive_enabled: adaptiveEnabled,
        difficulty_distribution: { easy: easyPct, medium: mediumPct, hard: hardPct },
        proctoring_policy: {
          ...(existingPolicy || {}),
          enabled: existingPolicy?.enabled ?? true,
          webcam_required: webcamRequired,
          require_camera_presence: webcamRequired ? requireCameraPresence : false,
          audio_monitoring_required: audioMonitoringRequired,
          max_audio_warnings: existingPolicy?.max_audio_warnings ?? 2,
          desktop_only: desktopOnly,
          fullscreen_required: existingPolicy?.fullscreen_required ?? true,
          auto_submit_on_tab_switch: existingPolicy?.auto_submit_on_tab_switch ?? true,
          max_camera_warnings: existingPolicy?.max_camera_warnings ?? 3,
          max_tab_switches: existingPolicy?.max_tab_switches ?? 5,
          max_fullscreen_exits: existingPolicy?.max_fullscreen_exits ?? 4,
          auto_submit_on_high_risk: existingPolicy?.auto_submit_on_high_risk ?? false,
          high_risk_threshold: existingPolicy?.high_risk_threshold ?? 85,
        },
      };
      if (editingId) {
        return apiRequest(`/admin/assessments/${editingId}`, { method: "PUT", body: JSON.stringify(body) });
      }
      return apiRequest("/admin/assessments", {
        method: "POST",
        body: JSON.stringify({ ...body, slug, category }),
      });
    },
    onSuccess: () => {
      pushToast(editingId ? "Assessment updated" : "Assessment created", "success");
      setOpen(false);
      setEditingId(null);
      queryClient.invalidateQueries({ queryKey: ["admin-assessments"] });
    },
    onError: (err) => pushToast(err instanceof ApiError ? err.message : "Failed to save assessment", "error"),
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => apiRequest(`/admin/assessments/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      pushToast("Assessment deleted", "success");
      queryClient.invalidateQueries({ queryKey: ["admin-assessments"] });
    },
  });

  return (
    <DashboardLayout variant="admin">
      <div className="space-y-5">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-xl font-bold text-slate-900">Assessment Templates &amp; Policies</h1>
            <p className="text-sm text-slate-600">Configure difficulty mixes, adaptive testing, desktop enforcement, and proctoring policies.</p>
          </div>
          <button
            type="button"
            onClick={openNew}
            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-700 px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-800"
          >
            <Plus className="h-3.5 w-3.5" />
            New Assessment
          </button>
        </div>

        {open && (
          <form
            onSubmit={(e: React.FormEvent) => {
              e.preventDefault();
              createMut.mutate();
            }}
            className="rounded-xl border border-slate-200 bg-white p-5 space-y-4 text-xs"
          >
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <input required placeholder="Title" value={title} onChange={(e) => setTitle(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2" />
              <input required disabled={Boolean(editingId)} placeholder="slug-id (lowercase-hyphens)" value={slug} onChange={(e) => setSlug(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 font-mono disabled:bg-slate-100" />
              <select value={category} onChange={(e) => setCategory(e.target.value as "general_knowledge" | "iq_reasoning")} className="rounded-lg border border-slate-300 px-3 py-2 bg-white">
                <option value="general_knowledge">General Knowledge</option>
                <option value="iq_reasoning">IQ &amp; Reasoning</option>
              </select>
            </div>
            <textarea required placeholder="Description (min 10 chars)" value={description} onChange={(e) => setDescription(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
              <div>
                <label className="text-slate-500 block mb-1">Questions</label>
                <input type="number" min={5} max={100} value={questionCount} onChange={(e) => setQuestionCount(Number(e.target.value))} className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5" />
              </div>
              <div>
                <label className="text-slate-500 block mb-1">Minutes</label>
                <input type="number" min={2} max={180} value={durationMinutes} onChange={(e) => setDurationMinutes(Number(e.target.value))} className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5" />
              </div>
              <div>
                <label className="text-slate-500 block mb-1">Easy %</label>
                <input type="number" value={easyPct} onChange={(e) => setEasyPct(Number(e.target.value))} className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5" />
              </div>
              <div>
                <label className="text-slate-500 block mb-1">Medium %</label>
                <input type="number" value={mediumPct} onChange={(e) => setMediumPct(Number(e.target.value))} className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5" />
              </div>
              <div>
                <label className="text-slate-500 block mb-1">Hard %</label>
                <input type="number" value={hardPct} onChange={(e) => setHardPct(Number(e.target.value))} className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5" />
              </div>
            </div>
            <div className="flex flex-wrap gap-5">
              <label className="flex items-center gap-2"><input type="checkbox" checked={adaptiveEnabled} onChange={(e) => setAdaptiveEnabled(e.target.checked)} /> Adaptive Testing</label>
              <label className="flex items-center gap-2"><input type="checkbox" checked={webcamRequired} onChange={(e) => setWebcamRequired(e.target.checked)} /> Webcam Mandatory</label>
              <label className="flex items-center gap-2"><input type="checkbox" checked={requireCameraPresence} disabled={!webcamRequired} onChange={(e) => setRequireCameraPresence(e.target.checked)} /> Live Face Presence Lock</label>
              <label className="flex items-center gap-2"><input type="checkbox" checked={audioMonitoringRequired} onChange={(e) => setAudioMonitoringRequired(e.target.checked)} /> Background Voice Guard</label>
              <label className="flex items-center gap-2"><input type="checkbox" checked={desktopOnly} onChange={(e) => setDesktopOnly(e.target.checked)} /> Desktop Only</label>
            </div>
            <button type="submit" className="rounded-lg bg-blue-700 px-4 py-2 font-semibold text-white">
              {editingId ? "Update Assessment" : "Create Assessment"}
            </button>
          </form>
        )}

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {items.map((a) => (
            <div key={a.id} className="rounded-xl border border-slate-200 bg-white p-5 space-y-2">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h2 className="text-sm font-bold text-slate-900">{a.title}</h2>
                  <p className="font-mono text-[11px] text-slate-400">{a.slug}</p>
                </div>
                <div className="flex items-center gap-2">
                  <button onClick={() => openEdit(a)} title="Edit" className="text-slate-500 hover:text-blue-700"><Pencil className="h-4 w-4" /></button>
                  <button onClick={() => deleteMut.mutate(a.id)} title="Delete" className="text-rose-500 hover:text-rose-700"><Trash2 className="h-4 w-4" /></button>
                </div>
              </div>
              <p className="text-xs text-slate-600">{a.description}</p>
              <div className="flex flex-wrap gap-2 pt-2 text-[11px] text-slate-600">
                <span className="rounded bg-slate-100 px-2 py-0.5">{a.question_count} Qs · {a.duration_minutes}m</span>
                <span className="rounded bg-slate-100 px-2 py-0.5">{a.adaptive_enabled ? "Adaptive" : "Fixed Distribution"}</span>
                {a.proctoring_policy.webcam_required && <span className="rounded bg-blue-50 text-blue-800 px-2 py-0.5">Webcam Required</span>}
                {a.proctoring_policy.desktop_only && <span className="rounded bg-amber-50 text-amber-800 px-2 py-0.5">Desktop Only</span>}
              </div>
            </div>
          ))}
        </div>
      </div>
    </DashboardLayout>
  );
}
