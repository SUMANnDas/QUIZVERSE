import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowRight, Brain, Camera, Clock, Compass, Mic, ShieldCheck, Users } from "lucide-react";
import { Navbar } from "../components/Navbar";
import { Footer } from "../components/Footer";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { ApiError, apiRequest } from "../services/api";
import type { PersonalitySession, SharePublicPreview } from "../types";

export function SharedExamInvitePage() {
  const { shareCode = "" } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { pushToast } = useToast();
  const [scalePoints, setScalePoints] = useState<5 | 7>(7);

  const { data: share, isLoading, error } = useQuery({
    queryKey: ["shared-preview", shareCode],
    queryFn: () => apiRequest<SharePublicPreview>(`/shares/${shareCode}`, { skipAuth: true }),
    enabled: Boolean(shareCode),
    retry: false,
  });

  const startPersMut = useMutation({
    mutationFn: () =>
      apiRequest<PersonalitySession>("/personality/start", {
        method: "POST",
        body: JSON.stringify({
          assessment_type: share?.personality_type || "big_five",
          scale_points: scalePoints,
          share_code: share?.share_code,
        }),
      }),
    onSuccess: (session) => {
      sessionStorage.removeItem("qv_pending_invite");
      navigate(`/personality/${session.session_id}`, { state: { session } });
    },
    onError: (err) => pushToast(err instanceof ApiError ? err.message : "Could not launch personality inventory", "error"),
  });

  const handleLaunchExam = () => {
    if (!share) return;
    sessionStorage.removeItem("qv_pending_invite");
    if (share.target_kind === "personality") {
      startPersMut.mutate();
      return;
    }
    navigate("/pre-exam", {
      state: {
        config: {
          assessment_id: share.assessment_id || undefined,
          share_code: share.share_code,
          assessment_title: share.title,
          category: share.category === "iq_reasoning" ? "iq_reasoning" : "general_knowledge",
          subcategory: share.subcategory || null,
          subcategories: share.subcategories,
          difficulty: share.difficulty,
          question_count: share.question_count,
          duration_minutes: share.duration_minutes,
          exam_mode: share.exam_mode,
          proctoring_policy: share.proctoring_policy,
        },
      },
    });
  };

  const rememberInviteAndGo = (path: "/login" | "/register") => {
    sessionStorage.setItem("qv_pending_invite", `/invite/${shareCode}`);
    navigate(path, { state: { from: `/invite/${shareCode}` } });
  };

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <Navbar />
      <main className="mx-auto flex w-full max-w-3xl flex-1 items-center justify-center px-4 py-12">
        {isLoading ? (
          <div className="w-full rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
            Loading candidate assessment invitation...
          </div>
        ) : error || !share ? (
          <div className="w-full rounded-2xl border border-rose-200 bg-white p-8 text-center space-y-4">
            <h1 className="text-xl font-bold text-slate-900">Invitation Unavailable</h1>
            <p className="text-sm text-slate-600">
              {error instanceof ApiError ? error.message : "This shared examination link is invalid, revoked, or expired."}
            </p>
            <Link
              to="/"
              className="inline-block rounded-lg bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800"
            >
              Return Home
            </Link>
          </div>
        ) : (
          <div className="w-full rounded-2xl border border-slate-200 bg-white shadow-lg overflow-hidden">
            <div className="bg-slate-950 p-6 sm:p-8 text-white space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-800 px-3 py-1 text-xs font-semibold text-blue-300">
                  {share.target_kind === "personality" ? <Compass className="h-3.5 w-3.5" /> : <Brain className="h-3.5 w-3.5" />}
                  Shared Examination Invitation
                </span>
                <span className="font-mono text-xs text-slate-400">Code: {share.share_code}</span>
              </div>
              <h1 className="text-2xl font-bold tracking-tight">{share.title}</h1>
              <p className="text-sm text-slate-300 leading-relaxed">{share.description}</p>
              <p className="inline-flex items-center gap-1.5 text-xs text-slate-400">
                <Users className="h-3.5 w-3.5" /> Prepared by <strong>{share.creator_name}</strong>
              </p>
            </div>

            <div className="p-6 sm:p-8 space-y-6">
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 text-xs">
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <span className="text-slate-500 block">Questions</span>
                  <span className="mt-1 block font-mono text-base font-bold text-slate-900">{share.question_count}</span>
                </div>
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <span className="text-slate-500 block">Time Limit</span>
                  <span className="mt-1 inline-flex items-center gap-1 font-mono text-base font-bold text-slate-900">
                    <Clock className="h-4 w-4 text-blue-700" />
                    {share.target_kind === "personality" ? "Untimed" : `${share.duration_minutes}m`}
                  </span>
                </div>
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <span className="text-slate-500 block">Mode</span>
                  <span className="mt-1 block text-sm font-bold capitalize text-slate-900">{share.exam_mode}</span>
                </div>
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <span className="text-slate-500 block">Difficulty</span>
                  <span className="mt-1 block text-sm font-bold capitalize text-slate-900">{share.difficulty}</span>
                </div>
              </div>

              {(share.preview_topics?.length ?? 0) > 0 && (
                <div className="space-y-2">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Included Topics / Dimensions</p>
                  <div className="flex flex-wrap gap-1.5">
                    {(share.preview_topics || []).map((t) => (
                      <span key={t} className="rounded-md bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700">
                        {t}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {share.target_kind !== "personality" ? (
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-2 text-xs text-slate-700">
                  <p className="flex items-center gap-1.5 font-semibold text-slate-900">
                    <ShieldCheck className="h-4 w-4 text-blue-700" />
                    Exam Safety &amp; Proctoring Verification
                  </p>
                  <p className="flex items-center gap-2">
                    <Camera className="h-3.5 w-3.5 text-slate-600 shrink-0" />
                    Live Webcam Presence: {share.proctoring_policy.webcam_required ? "Mandatory (pauses if covered or face missing)" : "Optional"}
                  </p>
                  <p className="flex items-center gap-2">
                    <Mic className="h-3.5 w-3.5 text-slate-600 shrink-0" />
                    Background Sound Guard: Warning popup on 1st speech detection; auto-cancel on 2nd detection.
                  </p>
                </div>
              ) : (
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 flex items-center justify-between gap-3">
                  <span className="text-xs font-semibold text-slate-700">Response Spectrum Options:</span>
                  <div className="inline-flex rounded-lg bg-slate-200 p-0.5 text-xs">
                    {[
                      { val: 7, label: "7-Point High Precision" },
                      { val: 5, label: "5-Point Quick Scale" },
                    ].map((s) => (
                      <button
                        key={s.val}
                        type="button"
                        onClick={() => setScalePoints(s.val as 5 | 7)}
                        className={`rounded-md px-3 py-1 font-semibold ${
                          scalePoints === s.val ? "bg-slate-900 text-white" : "text-slate-700"
                        }`}
                      >
                        {s.label}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {!user ? (
                <div className="space-y-3 pt-2 border-t border-slate-100">
                  <p className="text-xs text-slate-600">
                    Sign in or create a verified candidate account to launch this examination under your profile.
                  </p>
                  <div className="flex flex-col gap-3 sm:flex-row">
                    <button
                      type="button"
                      onClick={() => rememberInviteAndGo("/login")}
                      className="flex-1 rounded-xl bg-slate-900 py-3 text-sm font-semibold text-white hover:bg-slate-800"
                    >
                      Sign In &amp; Continue
                    </button>
                    <button
                      type="button"
                      onClick={() => rememberInviteAndGo("/register")}
                      className="flex-1 rounded-xl bg-blue-700 py-3 text-sm font-semibold text-white hover:bg-blue-800"
                    >
                      Create Candidate Account
                    </button>
                  </div>
                </div>
              ) : (
                <button
                  type="button"
                  disabled={startPersMut.isPending}
                  onClick={handleLaunchExam}
                  className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-slate-950 py-3.5 text-sm font-semibold text-white hover:bg-slate-800"
                >
                  {share.target_kind === "personality" ? "Start Behavioral Reflection Inventory" : "Proceed to Pre-Exam Verification"}
                  <ArrowRight className="h-4 w-4" />
                </button>
              )}
            </div>
          </div>
        )}
      </main>
      <Footer />
    </div>
  );
}
