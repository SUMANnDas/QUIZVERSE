import { useEffect, useRef, useState } from "react";
import type { QuestionPublic } from "../types";

interface QuestionRendererProps {
  question: QuestionPublic;
  value: string | number | string[] | null | undefined;
  onChange: (newValue: string | number | string[]) => void;
  disabled?: boolean;
}

export function QuestionRenderer({ question, value, onChange, disabled = false }: QuestionRendererProps) {
  const qtype = question.question_type;
  const [draftText, setDraftText] = useState<string>(value === null || value === undefined ? "" : String(value));
  const debounceRef = useRef<number | undefined>(undefined);
  const lastCommittedRef = useRef<string>(value === null || value === undefined ? "" : String(value));

  useEffect(() => {
    const incoming = value === null || value === undefined ? "" : String(value);
    setDraftText(incoming);
    lastCommittedRef.current = incoming;
    return () => {
      if (debounceRef.current) window.clearTimeout(debounceRef.current);
    };
  }, [question.question_id, value]);

  const commitDraft = (nextVal: string) => {
    if (debounceRef.current) window.clearTimeout(debounceRef.current);
    if (nextVal !== lastCommittedRef.current && nextVal.trim() !== "") {
      lastCommittedRef.current = nextVal;
      onChange(nextVal);
    }
  };

  const toggleMultiOption = (optId: string) => {
    if (disabled) return;
    const current = Array.isArray(value) ? value : [];
    if (current.includes(optId)) {
      onChange(current.filter((id) => id !== optId));
    } else {
      onChange([...current, optId]);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="rounded-md bg-slate-100 px-2.5 py-1 font-medium text-slate-700">{question.subcategory}</span>
        <span
          className={`rounded-md px-2.5 py-1 font-medium capitalize ${
            question.difficulty === "hard"
              ? "bg-amber-50 text-amber-800 border border-amber-200"
              : question.difficulty === "easy"
                ? "bg-emerald-50 text-emerald-800 border border-emerald-200"
                : "bg-blue-50 text-blue-800 border border-blue-200"
          }`}
        >
          {question.difficulty}
        </span>
        <span className="rounded-md border border-slate-200 px-2.5 py-1 text-slate-500 capitalize">
          {qtype.replace(/_/g, " ")}
        </span>
      </div>

      <h2 className="text-lg font-semibold text-slate-900 leading-relaxed">{question.statement}</h2>

      {question.image_data_url && (
        <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 flex justify-center">
          <img
            src={question.image_data_url}
            alt="Visual reasoning diagram"
            className="max-h-56 w-auto rounded-lg"
          />
        </div>
      )}

      {(qtype === "single_choice" || qtype === "image_based" || qtype === "logical_puzzle" || qtype === "true_false") && (
        <div className="space-y-2.5">
          {question.options.map((opt, idx) => {
            const selected = String(value ?? "").toLowerCase() === opt.id.toLowerCase();
            return (
              <button
                key={opt.id}
                type="button"
                disabled={disabled}
                onClick={() => onChange(opt.id)}
                className={`w-full flex items-center gap-3.5 rounded-xl border p-4 text-left transition-colors disabled:opacity-50 ${
                  selected
                    ? "border-blue-600 bg-blue-50/70 text-slate-900 ring-1 ring-blue-600"
                    : "border-slate-200 bg-white text-slate-700 hover:border-slate-300 hover:bg-slate-50"
                }`}
              >
                <span
                  className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-xs font-semibold uppercase ${
                    selected ? "bg-blue-700 text-white" : "bg-slate-100 text-slate-600"
                  }`}
                >
                  {qtype === "true_false" ? (opt.id === "true" ? "T" : "F") : String.fromCharCode(65 + idx)}
                </span>
                <span className="text-sm font-medium leading-snug">{opt.text}</span>
              </button>
            );
          })}
        </div>
      )}

      {qtype === "multiple_select" && (
        <div className="space-y-2.5">
          <p className="text-xs font-medium text-slate-500">Select all answers that apply.</p>
          {question.options.map((opt) => {
            const current = Array.isArray(value) ? value : [];
            const checked = current.includes(opt.id);
            return (
              <label
                key={opt.id}
                className={`flex cursor-pointer items-center gap-3.5 rounded-xl border p-4 transition-colors ${
                  checked
                    ? "border-blue-600 bg-blue-50/70 text-slate-900 ring-1 ring-blue-600"
                    : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                <input
                  type="checkbox"
                  disabled={disabled}
                  checked={checked}
                  onChange={() => toggleMultiOption(opt.id)}
                  className="h-4 w-4 rounded border-slate-300 text-blue-700 focus:ring-blue-600"
                />
                <span className="text-sm font-medium">{opt.text}</span>
              </label>
            );
          })}
        </div>
      )}

      {(qtype === "numerical" || qtype === "sequence") && (
        <div className="max-w-md space-y-2.5">
          <label className="block text-xs font-medium uppercase tracking-wider text-slate-500">
            {qtype === "numerical" ? "Enter numerical value" : "Enter next term in sequence"}
          </label>
          <div className="flex items-center gap-2">
            <input
              type={qtype === "numerical" ? "number" : "text"}
              step="any"
              disabled={disabled}
              value={draftText}
              onChange={(e) => {
                const v = e.target.value;
                setDraftText(v);
                if (debounceRef.current) window.clearTimeout(debounceRef.current);
                debounceRef.current = window.setTimeout(() => {
                  commitDraft(v);
                }, 850);
              }}
              onBlur={() => commitDraft(draftText)}
              placeholder={qtype === "numerical" ? "e.g. 42" : "e.g. 95 or F"}
              className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 font-mono text-base text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-100 disabled:opacity-50"
            />
            <button
              type="button"
              disabled={disabled || draftText.trim() === ""}
              onClick={() => commitDraft(draftText)}
              className="shrink-0 rounded-xl bg-slate-900 px-4 py-3 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-40"
            >
              Save
            </button>
          </div>
          <p className="text-[11px] text-slate-500">
            Automatically saves shortly after you finish typing, or click Save immediately.
          </p>
        </div>
      )}
    </div>
  );
}
