import { useCallback, useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, ArrowRight, Bookmark, CheckCircle2, Info, Layers, LayoutGrid, Share2, Sparkles } from "lucide-react";
import { DashboardLayout } from "../layouts/DashboardLayout";
import { useToast } from "../context/ToastContext";
import { ApiError, apiRequest } from "../services/api";
import type { PersonalityProfile, PersonalitySession } from "../types";

const SCALE_5_OPTIONS = [
  { val: 1, label: "Strongly Disagree", hint: "Almost never applies to me" },
  { val: 2, label: "Disagree", hint: "Rarely reflects my behavior" },
  { val: 3, label: "Neutral", hint: "Balanced or depends evenly" },
  { val: 4, label: "Agree", hint: "Often describes my approach" },
  { val: 5, label: "Strongly Agree", hint: "Consistently defines my style" },
];

const SCALE_7_OPTIONS = [
  { val: 1, label: "Strongly Disagree", hint: "Completely unlike me" },
  { val: 2, label: "Disagree", hint: "Mostly unlike me" },
  { val: 3, label: "Slightly Disagree", hint: "Mildly uncharacteristic" },
  { val: 4, label: "Neutral / Balanced", hint: "Situation-dependent" },
  { val: 5, label: "Slightly Agree", hint: "Mildly characteristic" },
  { val: 6, label: "Agree", hint: "Strongly describes me" },
  { val: 7, label: "Strongly Agree", hint: "Core defining tendency" },
];

const CONTEXT_TAGS = [
  { id: "consistent", label: "Consistent Habit" },
  { id: "situational", label: "Depends on Context" },
  { id: "aspirational", label: "Skill I'm Building" },
] as const;

export function PersonalityExamPage() {
  const { sessionId = "" } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const { pushToast } = useToast();

  const navSession = (location.state as { session?: PersonalitySession } | null)?.session || null;
  const [session, setSession] = useState<PersonalitySession | null>(navSession);
  const [responses, setResponses] = useState<Record<string, number>>(navSession?.responses || {});
  const [contextTags, setContextTags] = useState<Record<string, string>>(navSession?.context_tags || {});
  const [flaggedSet, setFlaggedSet] = useState<Set<string>>(new Set(navSession?.flagged_items || []));
  const [viewMode, setViewMode] = useState<"focus" | "list">("focus");
  const [currentIdx, setCurrentIdx] = useState(0);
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
        setContextTags(data.context_tags || {});
        setFlaggedSet(new Set(data.flagged_items || []));
      })
      .catch((err) => {
        pushToast(err instanceof ApiError ? err.message : "Could not load personality session", "error");
      })
      .finally(() => setLoading(false));
  }, [sessionId, navSession, navigate, pushToast]);

  const scalePoints = session?.scale_points === 7 ? 7 : 5;
  const likertOptions = scalePoints === 7 ? SCALE_7_OPTIONS : SCALE_5_OPTIONS;

  const persistChoice = useCallback(
    async (
      itemId: string,
      val: number,
      nextTag?: string,
      nextFlagged?: boolean
    ) => {
      setResponses((prev) => ({ ...prev, [itemId]: val }));
      try {
        await apiRequest(`/personality/${sessionId}/responses`, {
          method: "PUT",
          body: JSON.stringify({
            item_id: itemId,
            likert_value: val,
            ...(nextTag !== undefined ? { context_tag: nextTag } : {}),
            ...(nextFlagged !== undefined ? { flagged: nextFlagged } : {}),
          }),
        });
      } catch (err) {
        pushToast(err instanceof ApiError ? err.message : "Could not save response", "error");
      }
    },
    [sessionId, pushToast]
  );

  // Keyboard shortcuts (1-7 rating, Left/Right navigation) in Focus View
  useEffect(() => {
    if (!session || viewMode !== "focus") return;
    const handler = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      const num = Number(e.key);
      if (num >= 1 && num <= scalePoints) {
        const curItem = session.items[currentIdx];
        if (curItem) {
          void persistChoice(curItem.item_id, num, contextTags[curItem.item_id], flaggedSet.has(curItem.item_id));
        }
      } else if (e.key === "ArrowRight") {
        setCurrentIdx((i) => Math.min(session.items.length - 1, i + 1));
      } else if (e.key === "ArrowLeft") {
        setCurrentIdx((i) => Math.max(0, i - 1));
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [session, viewMode, scalePoints, currentIdx, contextTags, flaggedSet, persistChoice]);

  const traitSummary = useMemo(() => {
    if (!session) return [];
    const map = new Map<string, { total: number; rated: number }>();
    for (const item of session.items) {
      const cur = map.get(item.trait) || { total: 0, rated: 0 };
      cur.total += 1;
      if (responses[item.item_id]) cur.rated += 1;
      map.set(item.trait, cur);
    }
    return Array.from(map.entries()).map(([trait, counts]) => ({ trait, ...counts }));
  }, [session, responses]);

  if (loading) {
    return (
      <DashboardLayout>
        <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-600">
          Loading behavioral assessment studio...
        </div>
      </DashboardLayout>
    );
  }

  if (!session) {
    return (
      <DashboardLayout>
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center space-y-4">
          <p className="text-sm text-slate-700">Personality session not found. Launch an inventory from Assessments.</p>
          <button
            type="button"
            onClick={() => navigate("/assessments")}
            className="rounded-xl bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800"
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
  const currentItem = session.items[currentIdx];

  const handleSelect = (itemId: string, likertValue: number) => {
    void persistChoice(itemId, likertValue, contextTags[itemId], flaggedSet.has(itemId));
    if (viewMode === "focus" && currentIdx < totalItems - 1) {
      window.setTimeout(() => {
        setCurrentIdx((idx) => (idx < totalItems - 1 ? idx + 1 : idx));
      }, 180);
    }
  };

  const handleContextSelect = (itemId: string, tag: string) => {
    setContextTags((prev) => ({ ...prev, [itemId]: tag }));
    const existingVal = responses[itemId];
    if (existingVal) {
      void persistChoice(itemId, existingVal, tag, flaggedSet.has(itemId));
    }
  };

  const handleToggleFlag = (itemId: string) => {
    const next = new Set(flaggedSet);
    const nowFlagged = !next.has(itemId);
    if (nowFlagged) next.add(itemId);
    else next.delete(itemId);
    setFlaggedSet(next);
    const existingVal = responses[itemId];
    if (existingVal) {
      void persistChoice(itemId, existingVal, contextTags[itemId], nowFlagged);
    }
  };

  const handleShareInventory = async () => {
    try {
      const share = await apiRequest<{ share_url: string; share_path: string }>("/shares/", {
        method: "POST",
        body: JSON.stringify({
          title: session.title,
          description: session.description,
          target_kind: "personality",
          personality_type: session.assessment_type,
          scale_points: scalePoints,
          category: "personality",
        }),
      });
      const fullUrl = `${window.location.origin}${share.share_path}`;
      await navigator.clipboard.writeText(fullUrl).catch(() => {});
      pushToast(`Invite link copied: ${fullUrl}`, "success");
    } catch (err) {
      pushToast(err instanceof ApiError ? err.message : "Could not create share link", "error");
    }
  };

  const handleSubmit = async () => {
    if (answeredCount < totalItems) {
      const firstUnanswered = session.items.findIndex((it) => !responses[it.item_id]);
      if (firstUnanswered >= 0) setCurrentIdx(firstUnanswered);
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

  const renderStatementCard = (item: PersonalitySession["items"][number], idx: number) => {
    const current = responses[item.item_id];
    const activeTag = contextTags[item.item_id];
    const isFlagged = flaggedSet.has(item.item_id);

    return (
      <div
        key={item.item_id}
        className="rounded-2xl border border-slate-300 bg-white p-6 shadow-sm space-y-5"
      >
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
          <div className="space-y-1.5 flex-1">
            <div className="flex items-center gap-2">
              <span className="rounded-md bg-slate-900 px-2.5 py-0.5 font-mono text-[11px] font-bold text-white">
                STATEMENT {String(idx + 1).padStart(2, "0")} / {totalItems}
              </span>
              <span className="rounded-md bg-blue-950 px-2.5 py-0.5 text-[11px] font-semibold text-blue-100">
                {item.trait}
              </span>
            </div>
            <p className="text-base sm:text-lg font-semibold text-slate-950 leading-relaxed pt-1">{item.statement}</p>
          </div>
          <button
            type="button"
            onClick={() => handleToggleFlag(item.item_id)}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
              isFlagged
                ? "bg-amber-600 text-white hover:bg-amber-700"
                : "bg-slate-800 text-slate-100 hover:bg-slate-700"
            }`}
          >
            <Bookmark className="h-3.5 w-3.5" />
            {isFlagged ? "Flagged" : "Flag to Revisit"}
          </button>
        </div>

        {/* High-Contrast Dark Tactile Likert Options */}
        <div className={`grid gap-2.5 ${scalePoints === 7 ? "grid-cols-1 sm:grid-cols-7" : "grid-cols-1 sm:grid-cols-5"}`}>
          {likertOptions.map((opt) => {
            const selected = current === opt.val;
            return (
              <button
                key={opt.val}
                type="button"
                onClick={() => handleSelect(item.item_id, opt.val)}
                className={`group flex sm:flex-col items-center sm:justify-between gap-2.5 rounded-xl border p-3 text-left sm:text-center transition-all ${
                  selected
                    ? "border-blue-400 bg-blue-700 text-white shadow-md ring-2 ring-blue-500/40"
                    : "border-slate-700 bg-slate-900 text-slate-100 hover:bg-slate-800 hover:border-slate-500"
                }`}
              >
                <span
                  className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full font-mono text-xs font-bold ${
                    selected ? "bg-white text-blue-800" : "bg-slate-800 text-slate-200 border border-slate-600 group-hover:bg-slate-700"
                  }`}
                >
                  {opt.val}
                </span>
                <div className="min-w-0">
                  <span className="block text-xs font-bold leading-snug">{opt.label}</span>
                  <span className={`block text-[10px] mt-0.5 leading-tight ${selected ? "text-blue-100" : "text-slate-400"}`}>
                    {opt.hint}
                  </span>
                </div>
              </button>
            );
          })}
        </div>

        {/* Extra Reflection Nuance Option Bar */}
        <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-100">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            Self-Context Tag (Optional):
          </span>
          <div className="flex flex-wrap gap-1.5">
            {CONTEXT_TAGS.map((tag) => {
              const active = activeTag === tag.id;
              return (
                <button
                  key={tag.id}
                  type="button"
                  onClick={() => handleContextSelect(item.item_id, tag.id)}
                  className={`rounded-lg px-2.5 py-1 text-[11px] font-semibold transition-colors ${
                    active
                      ? "bg-slate-950 text-white ring-1 ring-slate-700"
                      : "bg-slate-700 text-slate-100 hover:bg-slate-800"
                  }`}
                >
                  {tag.label}
                </button>
              );
            })}
          </div>
        </div>
      </div>
    );
  };

  return (
    <DashboardLayout>
      <div className="max-w-7xl space-y-6">
        {/* Top Studio Banner */}
        <div className="rounded-2xl border border-slate-800 bg-slate-950 p-6 text-white shadow-lg space-y-4">
          <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <div className="inline-flex items-center gap-2 rounded-full bg-slate-800 px-3 py-1 text-[11px] font-semibold text-blue-300">
                <Sparkles className="h-3.5 w-3.5" />
                {scalePoints}-Point Nuanced Behavioral Spectrum · {totalItems} Items
              </div>
              <h1 className="mt-2 text-2xl font-bold tracking-tight text-white">{session.title}</h1>
              <p className="mt-1 text-sm text-slate-300 max-w-2xl">{session.description}</p>
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <button
                type="button"
                onClick={handleShareInventory}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3.5 py-2 text-xs font-semibold text-slate-100 hover:bg-slate-800"
              >
                <Share2 className="h-3.5 w-3.5" />
                Share Assessment Link
              </button>
              <div className="inline-flex rounded-lg border border-slate-700 bg-slate-900 p-1">
                <button
                  type="button"
                  onClick={() => setViewMode("focus")}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold ${
                    viewMode === "focus" ? "bg-blue-700 text-white" : "text-slate-300 hover:text-white"
                  }`}
                >
                  <Layers className="h-3.5 w-3.5" />
                  Guided Focus
                </button>
                <button
                  type="button"
                  onClick={() => setViewMode("list")}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold ${
                    viewMode === "list" ? "bg-blue-700 text-white" : "text-slate-300 hover:text-white"
                  }`}
                >
                  <LayoutGrid className="h-3.5 w-3.5" />
                  All Items View
                </button>
              </div>
            </div>
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <span className="text-slate-300">
                Progress: <strong className="text-white">{answeredCount}</strong> of{" "}
                <strong className="text-white">{totalItems}</strong> statements rated
              </span>
              <span className="font-mono font-bold text-blue-300">{progressPct}% Complete</span>
            </div>
            <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
              <div className="h-full bg-blue-500 transition-all duration-300" style={{ width: `${progressPct}%` }} />
            </div>
          </div>

          <div className="flex items-start gap-2 rounded-xl border border-slate-800 bg-slate-900/90 p-3 text-xs text-slate-300">
            <Info className="h-4 w-4 text-blue-400 shrink-0 mt-0.5" />
            <span>{session.disclaimer} Use keys 1–{scalePoints} &amp; Left/Right arrows in Focus view.</span>
          </div>
        </div>

        {/* Main Two-Column Behavioral Studio */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="lg:col-span-8 space-y-5">
            {viewMode === "focus" && currentItem ? (
              <>
                {renderStatementCard(currentItem, currentIdx)}
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <button
                    type="button"
                    disabled={currentIdx === 0}
                    onClick={() => setCurrentIdx((i) => Math.max(0, i - 1))}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-slate-800 px-4 py-2.5 text-xs font-semibold text-white hover:bg-slate-700 disabled:opacity-40"
                  >
                    <ArrowLeft className="h-4 w-4" />
                    Previous Statement
                  </button>

                  <div className="flex items-center gap-2.5">
                    <button
                      type="button"
                      onClick={() => {
                        const nextUnanswered = session.items.findIndex((it, i) => i > currentIdx && !responses[it.item_id]);
                        if (nextUnanswered >= 0) setCurrentIdx(nextUnanswered);
                        else {
                          const anyUnanswered = session.items.findIndex((it) => !responses[it.item_id]);
                          if (anyUnanswered >= 0) setCurrentIdx(anyUnanswered);
                        }
                      }}
                      className="rounded-xl bg-slate-700 px-4 py-2.5 text-xs font-semibold text-white hover:bg-slate-600"
                    >
                      Jump to Unanswered
                    </button>
                    {currentIdx < totalItems - 1 ? (
                      <button
                        type="button"
                        onClick={() => setCurrentIdx((i) => Math.min(totalItems - 1, i + 1))}
                        className="inline-flex items-center gap-1.5 rounded-xl bg-slate-950 px-5 py-2.5 text-xs font-semibold text-white hover:bg-slate-800"
                      >
                        Next Statement
                        <ArrowRight className="h-4 w-4" />
                      </button>
                    ) : (
                      <button
                        type="button"
                        disabled={submitting}
                        onClick={handleSubmit}
                        className="inline-flex items-center gap-1.5 rounded-xl bg-blue-700 px-5 py-2.5 text-xs font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
                      >
                        <CheckCircle2 className="h-4 w-4" />
                        {submitting ? "Generating Profile..." : "Generate Personality Profile"}
                      </button>
                    )}
                  </div>
                </div>
              </>
            ) : (
              <div className="space-y-4">
                {session.items.map((item, idx) => renderStatementCard(item, idx))}
              </div>
            )}
          </div>

          {/* Right Sidebar Navigator + Dimension Tracker */}
          <aside className="lg:col-span-4 space-y-5">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">Statement Navigator</h2>
              <div className="grid grid-cols-6 gap-2">
                {session.items.map((item, idx) => {
                  const isRated = Boolean(responses[item.item_id]);
                  const isFlagged = flaggedSet.has(item.item_id);
                  const isCurrent = viewMode === "focus" && idx === currentIdx;
                  return (
                    <button
                      key={item.item_id}
                      type="button"
                      onClick={() => {
                        setViewMode("focus");
                        setCurrentIdx(idx);
                      }}
                      className={`h-9 rounded-lg font-mono text-xs font-bold transition-all ${
                        isCurrent
                          ? "bg-blue-700 text-white ring-2 ring-blue-400"
                          : isFlagged
                            ? "bg-amber-600 text-white"
                            : isRated
                              ? "bg-slate-900 text-white"
                              : "bg-slate-200 text-slate-800 hover:bg-slate-300"
                      }`}
                    >
                      {idx + 1}
                    </button>
                  );
                })}
              </div>

              <div className="pt-3 border-t border-slate-100 space-y-2.5">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Trait Coverage</p>
                {traitSummary.map((t) => (
                  <div key={t.trait} className="space-y-1">
                    <div className="flex justify-between text-xs font-medium text-slate-700">
                      <span>{t.trait}</span>
                      <span className="font-mono text-slate-900">
                        {t.rated}/{t.total}
                      </span>
                    </div>
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                      <div
                        className={`h-full rounded-full ${t.rated >= t.total ? "bg-emerald-600" : "bg-slate-900"}`}
                        style={{ width: `${Math.round((t.rated / Math.max(1, t.total)) * 100)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>

              <button
                type="button"
                disabled={submitting}
                onClick={handleSubmit}
                className="w-full rounded-xl bg-slate-950 py-3 text-xs font-bold uppercase tracking-wide text-white hover:bg-slate-800 disabled:opacity-50"
              >
                {submitting ? "Scoring Dimensions..." : `Submit Profile (${answeredCount}/${totalItems})`}
              </button>
            </div>
          </aside>
        </div>
      </div>
    </DashboardLayout>
  );
}
