import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Camera, Radio, ShieldAlert } from "lucide-react";
import { DashboardLayout } from "../layouts/DashboardLayout";
import { useToast } from "../context/ToastContext";
import { ApiError, apiRequest, buildAuthenticatedWsUrl } from "../services/api";
import type { ProctoringSessionItem } from "../types";

export function AdminLiveProctoringPage() {
  const { pushToast } = useToast();
  const queryClient = useQueryClient();
  const [wsConnected, setWsConnected] = useState(false);
  const [liveFeed, setLiveFeed] = useState<string[]>([]);
  const [reviewModal, setReviewModal] = useState<{ id: string; title: string } | null>(null);
  const [decision, setDecision] = useState<"approve" | "flag" | "invalidate">("approve");
  const [notes, setNotes] = useState("");

  const { data: sessions = [], refetch } = useQuery({
    queryKey: ["admin-proctoring-sessions"],
    queryFn: () => apiRequest<ProctoringSessionItem[]>("/admin/proctoring/sessions"),
    refetchInterval: 15000,
  });

  useEffect(() => {
    let cancelled = false;
    let ws: WebSocket | null = null;
    let pingTimer: number | undefined;
    let reconnectTimer: number | undefined;

    const connect = async () => {
      try {
        const url = await buildAuthenticatedWsUrl("/ws/admin/proctoring", "admin_proctoring");
        if (cancelled) return;
        ws = new WebSocket(url);
        ws.onopen = () => {
          setWsConnected(true);
          pingTimer = window.setInterval(() => {
            if (ws?.readyState === WebSocket.OPEN) {
              ws.send("ping");
            }
          }, 25000);
        };
        ws.onclose = () => {
          setWsConnected(false);
          if (pingTimer) window.clearInterval(pingTimer);
          if (!cancelled) {
            reconnectTimer = window.setTimeout(() => {
              void connect();
            }, 4000);
          }
        };
        ws.onerror = () => setWsConnected(false);
        ws.onmessage = (ev) => {
          try {
            const msg = JSON.parse(ev.data);
            if (msg.type === "proctoring_event" || msg.type === "cv_telemetry") {
              setLiveFeed((prev) => [
                `${new Date().toLocaleTimeString()} · Session ${String(msg.exam_session_id).slice(-6)} · ${
                  msg.type === "proctoring_event" ? msg.event?.event_type : `${msg.face_status} / ${msg.head_pose}`
                } (Risk: ${msg.risk_score})`,
                ...prev.slice(0, 14),
              ]);
              void refetch();
            }
          } catch {
            // ignore malformed ws message
          }
        };
      } catch {
        setWsConnected(false);
      }
    };

    void connect();
    return () => {
      cancelled = true;
      if (pingTimer) window.clearInterval(pingTimer);
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, [refetch]);

  const reviewMut = useMutation({
    mutationFn: () =>
      apiRequest(`/admin/proctoring/sessions/${reviewModal?.id}/review`, {
        method: "POST",
        body: JSON.stringify({ action: decision, admin_notes: notes }),
      }),
    onSuccess: () => {
      pushToast("Proctoring review decision saved", "success");
      setReviewModal(null);
      setNotes("");
      queryClient.invalidateQueries({ queryKey: ["admin-proctoring-sessions"] });
    },
    onError: (err) => pushToast(err instanceof ApiError ? err.message : "Failed to save decision", "error"),
  });

  const riskBadge = (level: string, score: number) => {
    if (level === "high") return `bg-rose-50 text-rose-800 border-rose-200`;
    if (level === "moderate") return `bg-amber-50 text-amber-800 border-amber-200`;
    if (level === "low" || score >= 20) return `bg-blue-50 text-blue-800 border-blue-200`;
    return `bg-emerald-50 text-emerald-800 border-emerald-200`;
  };

  return (
    <DashboardLayout variant="admin">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold text-slate-900">Live Proctoring &amp; Integrity Review</h1>
            <p className="text-sm text-slate-600">Real-time WebSocket CV telemetry, risk scoring, and human evidence review.</p>
          </div>
          <span
            className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium ${
              wsConnected ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-slate-200 bg-white text-slate-500"
            }`}
          >
            <Radio className="h-3.5 w-3.5" />
            {wsConnected ? "WebSocket Stream Live" : "Polling Mode"}
          </span>
        </div>

        {liveFeed.length > 0 && (
          <div className="rounded-xl border border-slate-200 bg-slate-900 p-4 text-xs font-mono text-slate-200 space-y-1">
            <p className="text-[11px] uppercase tracking-wider text-blue-400 font-sans font-semibold mb-1.5">
              Real-Time Telemetry Stream
            </p>
            {liveFeed.map((line, i) => (
              <div key={i} className="truncate">{line}</div>
            ))}
          </div>
        )}

        <div className="space-y-4">
          {sessions.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
              No proctored examination sessions recorded yet.
            </div>
          ) : (
            sessions.map((s) => (
              <div key={s.id} className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <h2 className="text-sm font-bold text-slate-900">{s.user_name || s.user_email || s.user_id}</h2>
                      <span className={`rounded-md border px-2 py-0.5 text-[11px] font-semibold capitalize ${riskBadge(s.risk_level, s.risk_score)}`}>
                        Risk {s.risk_score} ({s.risk_level})
                      </span>
                      <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium capitalize text-slate-700">
                        Review: {s.review_status}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 mt-0.5">
                      {s.assessment_title} · Session {s.exam_session_id} · Status: {s.status}
                    </p>
                  </div>

                  <button
                    type="button"
                    onClick={() => setReviewModal({ id: s.id, title: s.assessment_title || s.exam_session_id })}
                    className="rounded-lg bg-slate-900 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                  >
                    Record Decision
                  </button>
                </div>

                <div className="grid grid-cols-2 gap-3 sm:grid-cols-5 text-xs">
                  <div className="rounded-lg bg-slate-50 p-2.5">
                    <span className="text-slate-500 block">Camera</span>
                    <span className="font-semibold text-slate-900 inline-flex items-center gap-1 mt-0.5">
                      <Camera className="h-3.5 w-3.5" /> {s.camera_connected ? "Connected" : "Off"}
                    </span>
                  </div>
                  <div className="rounded-lg bg-slate-50 p-2.5">
                    <span className="text-slate-500 block">Faces Detected</span>
                    <span className="font-semibold text-slate-900 mt-0.5 block">{s.faces_detected} ({s.face_status.replace(/_/g, " ")})</span>
                  </div>
                  <div className="rounded-lg bg-slate-50 p-2.5">
                    <span className="text-slate-500 block">Head / Gaze</span>
                    <span className="font-semibold text-slate-900 mt-0.5 block">{s.head_pose.replace(/_/g, " ")} / {s.gaze_status}</span>
                  </div>
                  <div className="rounded-lg bg-slate-50 p-2.5">
                    <span className="text-slate-500 block">Browser Alerts</span>
                    <span className="font-mono font-semibold text-slate-900 mt-0.5 block">{s.browser_violations}</span>
                  </div>
                  <div className="rounded-lg bg-slate-50 p-2.5">
                    <span className="text-slate-500 block">Device Alerts</span>
                    <span className="font-mono font-semibold text-slate-900 mt-0.5 block">{s.device_alerts}</span>
                  </div>
                </div>

                {s.latest_events.length > 0 && (
                  <div className="border-t border-slate-100 pt-3">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-2">Recent Integrity Events</p>
                    <div className="flex flex-wrap gap-2">
                      {s.latest_events.slice(0, 6).map((ev) => (
                        <span
                          key={ev.id}
                          className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] text-slate-700"
                        >
                          <ShieldAlert className="h-3 w-3 text-amber-600" />
                          {ev.event_type.replace(/_/g, " ")} (+{ev.risk_points})
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      </div>

      {reviewModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl space-y-4">
            <h2 className="text-base font-bold text-slate-900">Review Session: {reviewModal.title}</h2>
            <select
              value={decision}
              onChange={(e) => setDecision(e.target.value as "approve" | "flag" | "invalidate")}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="approve">Approve Result</option>
              <option value="flag">Flag for Investigation</option>
              <option value="invalidate">Invalidate Examination</option>
            </select>
            <textarea
              rows={3}
              required
              placeholder="Mandatory administrator review notes..."
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <div className="flex justify-end gap-2">
              <button onClick={() => setReviewModal(null)} className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-medium">Cancel</button>
              <button onClick={() => reviewMut.mutate()} className="rounded-lg bg-blue-700 px-4 py-2 text-xs font-semibold text-white">Submit Review</button>
            </div>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
}
