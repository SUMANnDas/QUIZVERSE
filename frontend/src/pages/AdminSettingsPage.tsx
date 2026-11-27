import React, { useEffect, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { DashboardLayout } from "../layouts/DashboardLayout";
import { useToast } from "../context/ToastContext";
import { ApiError, apiRequest } from "../services/api";

interface SystemSettings {
  single_active_session: boolean;
  adaptive_testing_enabled: boolean;
  default_proctoring_enabled: boolean;
  custom_difficulty_levels: string[];
  event_dedup_window_seconds: number;
  risk_decay_per_minute: number;
  auto_pause_threshold: number;
  auto_submit_threshold: number;
  risk_weights: Record<string, number>;
}

interface AuditLogItem {
  id: string;
  actor_email: string;
  action: string;
  target_type: string;
  target_id: string;
  created_at: string;
}

export function AdminSettingsPage() {
  const { pushToast } = useToast();
  const [form, setForm] = useState<SystemSettings | null>(null);
  const [levelsInput, setLevelsInput] = useState("");

  const { data: settings } = useQuery({
    queryKey: ["admin-settings"],
    queryFn: () => apiRequest<SystemSettings>("/admin/settings"),
  });

  const { data: auditData } = useQuery({
    queryKey: ["admin-audit-logs"],
    queryFn: () => apiRequest<{ items: AuditLogItem[] }>("/admin/audit-logs?page=1&page_size=25"),
  });

  useEffect(() => {
    if (settings) {
      setForm(settings);
      setLevelsInput((settings.custom_difficulty_levels || ["easy", "medium", "hard"]).join(", "));
    }
  }, [settings]);

  const saveMut = useMutation({
    mutationFn: () => {
      if (!form) throw new Error("Not loaded");
      const customLevels = levelsInput
        .split(",")
        .map((s) => s.trim().toLowerCase())
        .filter(Boolean);
      return apiRequest("/admin/settings", {
        method: "PUT",
        body: JSON.stringify({
          single_active_session: form.single_active_session,
          adaptive_testing_enabled: form.adaptive_testing_enabled,
          default_proctoring_enabled: form.default_proctoring_enabled,
          custom_difficulty_levels: customLevels,
          event_dedup_window_seconds: Number(form.event_dedup_window_seconds),
          risk_decay_per_minute: Number(form.risk_decay_per_minute),
          auto_pause_threshold: Number(form.auto_pause_threshold),
          auto_submit_threshold: Number(form.auto_submit_threshold),
          risk_weights: form.risk_weights,
        }),
      });
    },
    onSuccess: () => pushToast("System settings updated", "success"),
    onError: (err) => pushToast(err instanceof ApiError ? err.message : "Save failed", "error"),
  });

  return (
    <DashboardLayout variant="admin">
      <div className="space-y-6">
        <h1 className="text-xl font-bold text-slate-900">System Settings &amp; Immutable Audit Trail</h1>

        {form && (
          <form
            onSubmit={(e: React.FormEvent) => {
              e.preventDefault();
              saveMut.mutate();
            }}
            className="rounded-2xl border border-slate-200 bg-white p-6 space-y-5 text-sm"
          >
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={form.single_active_session}
                  onChange={(e) => setForm({ ...form, single_active_session: e.target.checked })}
                />
                <span>Enforce single active exam session</span>
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={form.adaptive_testing_enabled}
                  onChange={(e) => setForm({ ...form, adaptive_testing_enabled: e.target.checked })}
                />
                <span>Allow adaptive testing mode</span>
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={form.default_proctoring_enabled}
                  onChange={(e) => setForm({ ...form, default_proctoring_enabled: e.target.checked })}
                />
                <span>Enable default browser proctoring</span>
              </label>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-4 text-xs">
              <div>
                <label className="block font-medium text-slate-500 mb-1">Difficulty Tiers (comma-separated)</label>
                <input value={levelsInput} onChange={(e) => setLevelsInput(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              </div>
              <div>
                <label className="block font-medium text-slate-500 mb-1">Dedup Cooldown (sec)</label>
                <input
                  type="number"
                  value={form.event_dedup_window_seconds}
                  onChange={(e) => setForm({ ...form, event_dedup_window_seconds: Number(e.target.value) })}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono"
                />
              </div>
              <div>
                <label className="block font-medium text-slate-500 mb-1">Risk Decay / Min</label>
                <input
                  type="number"
                  value={form.risk_decay_per_minute}
                  onChange={(e) => setForm({ ...form, risk_decay_per_minute: Number(e.target.value) })}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono"
                />
              </div>
              <div>
                <label className="block font-medium text-slate-500 mb-1">Auto-Submit Risk Threshold</label>
                <input
                  type="number"
                  value={form.auto_submit_threshold}
                  onChange={(e) => setForm({ ...form, auto_submit_threshold: Number(e.target.value) })}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono"
                />
              </div>
            </div>

            <div>
              <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">Configurable Proctoring Risk Weights</h2>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 text-xs">
                {Object.entries(form.risk_weights || {}).map(([k, v]) => (
                  <div key={k} className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2">
                    <span className="capitalize text-slate-700 truncate mr-2">{k.replace(/_/g, " ")}</span>
                    <input
                      type="number"
                      min={0}
                      max={100}
                      value={v}
                      onChange={(e) =>
                        setForm({ ...form, risk_weights: { ...form.risk_weights, [k]: Number(e.target.value) } })
                      }
                      className="w-14 rounded border border-slate-300 bg-white px-1.5 py-1 text-right font-mono"
                    />
                  </div>
                ))}
              </div>
            </div>

            <button type="submit" disabled={saveMut.isPending} className="rounded-lg bg-blue-700 px-5 py-2 text-xs font-semibold text-white hover:bg-blue-800">
              Save Configuration
            </button>
          </form>
        )}

        <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3">
          <h2 className="text-sm font-semibold text-slate-900">Immutable Security &amp; Admin Audit Log</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-3 py-2">Timestamp</th>
                  <th className="px-3 py-2">Actor</th>
                  <th className="px-3 py-2">Action</th>
                  <th className="px-3 py-2">Target</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(auditData?.items || []).map((log) => (
                  <tr key={log.id}>
                    <td className="px-3 py-2 font-mono text-slate-500">{new Date(log.created_at).toLocaleString()}</td>
                    <td className="px-3 py-2 text-slate-800">{log.actor_email}</td>
                    <td className="px-3 py-2 font-semibold text-slate-900">{log.action}</td>
                    <td className="px-3 py-2 font-mono text-slate-500">{log.target_type}:{log.target_id}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
