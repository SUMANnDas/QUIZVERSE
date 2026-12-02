import React, { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Share2 } from "lucide-react";
import { DashboardLayout } from "../layouts/DashboardLayout";
import { ShareExamModal } from "../components/ShareExamModal";
import { apiRequest } from "../services/api";
import type { CatalogMetadata } from "../types";

export function AssessmentConfigPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const prefill = (location.state as { category?: string; subcategory?: string; exam_mode?: string } | null) || {};

  const { data: catalog } = useQuery({
    queryKey: ["catalog"],
    queryFn: () => apiRequest<CatalogMetadata>("/assessments/catalog", { skipAuth: true }),
  });

  const [category, setCategory] = useState<"general_knowledge" | "iq_reasoning">(
    prefill.category === "iq_reasoning" ? "iq_reasoning" : "general_knowledge"
  );
  const [subcategory, setSubcategory] = useState<string>(prefill.subcategory || "all");
  const [difficulty, setDifficulty] = useState<string>("mixed");
  const [questionCount, setQuestionCount] = useState<number>(10);
  const [durationMinutes, setDurationMinutes] = useState<number>(15);
  const [examMode, setExamMode] = useState<"standard" | "adaptive" | "practice">(
    prefill.exam_mode === "adaptive" ? "adaptive" : "standard"
  );
  const [enableWebcam, setEnableWebcam] = useState<boolean>(true);
  const [shareModalOpen, setShareModalOpen] = useState<boolean>(false);

  const subList =
    category === "general_knowledge"
      ? catalog?.general_knowledge_subcategories || []
      : catalog?.iq_reasoning_subcategories || [];

  const handleProceed = (e: React.FormEvent) => {
    e.preventDefault();
    navigate("/pre-exam", {
      state: {
        config: {
          assessment_title: `Custom ${category === "iq_reasoning" ? "IQ & Reasoning" : "General Knowledge"}${subcategory !== "all" ? ` — ${subcategory}` : ""}`,
          category,
          subcategory: subcategory === "all" ? null : subcategory,
          difficulty,
          question_count: questionCount,
          duration_minutes: durationMinutes,
          exam_mode: examMode,
          proctoring_policy: {
            enabled: examMode !== "practice",
            webcam_required: enableWebcam,
            require_camera_presence: enableWebcam,
            audio_monitoring_required: examMode !== "practice",
            max_audio_warnings: 2,
            desktop_only: false,
            fullscreen_required: examMode !== "practice",
            auto_submit_on_tab_switch: examMode !== "practice",
            max_camera_warnings: 3,
            max_tab_switches: 1,
            max_fullscreen_exits: 4,
            auto_submit_on_high_risk: false,
            high_risk_threshold: 85,
          },
        },
      },
    });
  };

  return (
    <DashboardLayout>
      <div className="max-w-3xl space-y-6">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Configure Custom Examination</h1>
          <p className="text-sm text-slate-600">Tailor domain coverage, difficulty mode, pacing, and proctoring options.</p>
        </div>

        <form onSubmit={handleProceed} className="rounded-2xl border border-slate-200 bg-white p-6 space-y-5">
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">Category</label>
              <select
                value={category}
                onChange={(e) => {
                  setCategory(e.target.value as "general_knowledge" | "iq_reasoning");
                  setSubcategory("all");
                }}
                className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm bg-white"
              >
                <option value="general_knowledge">General Knowledge (11 domains)</option>
                <option value="iq_reasoning">IQ &amp; Logical Reasoning (10 domains)</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">Subcategory</label>
              <select
                value={subcategory}
                onChange={(e) => setSubcategory(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm bg-white"
              >
                <option value="all">All Subcategories (Balanced Mix)</option>
                {subList.map((s) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">Difficulty Level</label>
              <select
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm bg-white capitalize"
              >
                <option value="mixed">Mixed (30% Easy / 40% Med / 30% Hard)</option>
                {(catalog?.difficulty_levels || ["easy", "medium", "hard"]).map((d) => (
                  <option key={d} value={d}>{d}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">Examination Mode</label>
              <select
                value={examMode}
                onChange={(e) => setExamMode(e.target.value as "standard" | "adaptive" | "practice")}
                className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm bg-white"
              >
                <option value="standard">Standard Timed Examination</option>
                <option value="adaptive">Adaptive Difficulty Mode</option>
                <option value="practice">Practice Mode (Reduced Restrictions)</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">Number of Questions</label>
              <input
                type="number"
                min={3}
                max={50}
                value={questionCount}
                onChange={(e) => setQuestionCount(Number(e.target.value))}
                className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm font-mono"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">Duration (Minutes)</label>
              <input
                type="number"
                min={2}
                max={180}
                value={durationMinutes}
                onChange={(e) => setDurationMinutes(Number(e.target.value))}
                className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm font-mono"
              />
            </div>
          </div>

          <label className="flex items-start gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 cursor-pointer">
            <input
              type="checkbox"
              checked={enableWebcam}
              onChange={(e) => setEnableWebcam(e.target.checked)}
              className="mt-1 h-4 w-4 rounded border-slate-300 text-blue-700"
            />
            <div>
              <p className="text-sm font-semibold text-slate-900">
                Enable Mandatory Live Camera Presence &amp; Voice Guard
              </p>
              <p className="text-xs text-slate-600 mt-0.5">
                Locks the exam if no verified person is visible or if the lens is covered, and warns/cancels on background speech. Frames remain ephemeral in memory.
              </p>
            </div>
          </label>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
            <button
              type="button"
              onClick={() => setShareModalOpen(true)}
              className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white hover:bg-slate-800"
            >
              <Share2 className="h-4 w-4" />
              Share This Configuration
            </button>
            <button
              type="submit"
              className="inline-flex items-center gap-2 rounded-lg bg-blue-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-800"
            >
              Review Instructions &amp; Device Check
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </form>
      </div>
      <ShareExamModal
        open={shareModalOpen}
        onClose={() => setShareModalOpen(false)}
        prefill={{
          target_kind: "custom_exam",
          title: `Custom ${category === "iq_reasoning" ? "IQ & Reasoning" : "General Knowledge"}${
            subcategory !== "all" ? ` — ${subcategory}` : ""
          }`,
          category,
          subcategory: subcategory === "all" ? null : subcategory,
          subcategories: subcategory === "all" ? [] : [subcategory],
          difficulty,
          question_count: questionCount,
          duration_minutes: durationMinutes,
          exam_mode: examMode,
        }}
      />
    </DashboardLayout>
  );
}
