import { useState } from "react";
import { X } from "lucide-react";
import { QuizverseLogo } from "./QuizverseLogo";

export function Footer() {
  const [modalDoc, setModalDoc] = useState<"privacy" | "terms" | "contact" | null>(null);

  return (
    <footer className="border-t border-slate-200 bg-white">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 gap-8 md:grid-cols-4">
          <div className="col-span-1 md:col-span-2 space-y-3">
            <QuizverseLogo />
            <p className="max-w-md text-sm text-slate-600 leading-relaxed">
              QUIZVERSE delivers server-authoritative cognitive assessments, normalized behavioral self-reflection
              frameworks, and transparent AI-assisted proctoring with privacy-by-design safeguards.
            </p>
          </div>
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-900">Platform</h3>
            <ul className="mt-3 space-y-2 text-sm text-slate-600">
              <li><a href="/#categories" className="hover:text-slate-900">General Knowledge & IQ</a></li>
              <li><a href="/#categories" className="hover:text-slate-900">Personality Frameworks</a></li>
              <li><a href="/#security" className="hover:text-slate-900">Proctoring Integrity</a></li>
              <li><a href="/#faq" className="hover:text-slate-900">Frequently Asked Questions</a></li>
            </ul>
          </div>
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-900">Governance</h3>
            <ul className="mt-3 space-y-2 text-sm text-slate-600">
              <li>
                <button type="button" onClick={() => setModalDoc("privacy")} className="hover:text-slate-900">
                  Privacy & Webcam Policy
                </button>
              </li>
              <li>
                <button type="button" onClick={() => setModalDoc("terms")} className="hover:text-slate-900">
                  Terms of Assessment
                </button>
              </li>
              <li>
                <button type="button" onClick={() => setModalDoc("contact")} className="hover:text-slate-900">
                  Contact & Support
                </button>
              </li>
            </ul>
          </div>
        </div>
        <div className="mt-10 border-t border-slate-100 pt-6 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-slate-500">
          <p>&copy; {new Date().getFullYear()} QUIZVERSE Assessment Systems. Built for reliable evaluation.</p>
          <p>Personality assessments provide non-clinical self-reflection indicators only.</p>
        </div>
      </div>

      {modalDoc && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h4 className="text-base font-semibold text-slate-900">
                {modalDoc === "privacy"
                  ? "Privacy & Webcam Processing Policy"
                  : modalDoc === "terms"
                    ? "Terms of Assessment"
                    : "Contact QUIZVERSE Support"}
              </h4>
              <button onClick={() => setModalDoc(null)} className="rounded-md p-1 text-slate-400 hover:text-slate-600">
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="mt-4 space-y-3 text-sm text-slate-600 leading-relaxed">
              {modalDoc === "privacy" && (
                <>
                  <p>
                    Webcam proctoring operates strictly with explicit candidate consent after a live camera preview check.
                    Frames are analyzed ephemerally in memory by the Python OpenCV/MediaPipe service; raw video is not
                    stored continuously by default.
                  </p>
                  <p>
                    Only structured integrity events (timestamp, event category, risk weight) are persisted for authorized
                    administrator review.
                  </p>
                </>
              )}
              {modalDoc === "terms" && (
                <>
                  <p>
                    Examinations use server-side timers, randomized question/option ordering, and automated scoring.
                    Browser-based proctoring signals act as integrity indicators alongside human review—no single signal
                    constitutes automatic proof of misconduct.
                  </p>
                  <p>
                    Personality inventories are self-report reflection tools and do not represent medical or psychological diagnoses.
                  </p>
                </>
              )}
              {modalDoc === "contact" && (
                <>
                  <p>For technical support, enterprise onboarding, or privacy inquiries:</p>
                  <p className="font-mono text-xs bg-slate-50 border border-slate-200 rounded-lg p-3 text-slate-800">
                    support@quizverse.local · security@quizverse.local
                  </p>
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </footer>
  );
}
