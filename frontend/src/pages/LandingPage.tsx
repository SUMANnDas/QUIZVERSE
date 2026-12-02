import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  ArrowRight,
  BarChart2,
  Brain,
  Camera,
  CheckCircle2,
  ChevronDown,
  Clock,
  Compass,
  Lock,
  ShieldCheck,
  Sliders,
} from "lucide-react";
import { Navbar } from "../components/Navbar";
import { Footer } from "../components/Footer";
import { apiRequest } from "../services/api";

interface PublicStats {
  verified_questions: number;
  subcategories_count: number;
  personality_frameworks: number;
  assessments_completed: number;
  registered_learners: number;
}

const FAQS = [
  {
    q: "How does QUIZVERSE ensure assessment integrity without compromising privacy?",
    a: "Timing, question selection, and option shuffling are controlled strictly on the server. When webcam proctoring is enabled for an assessment, candidates first review a policy disclosure, test their camera preview, and provide explicit consent. Frames are analyzed ephemerally in memory—raw video is not stored continuously.",
  },
  {
    q: "What is the difference between Standard and Adaptive examination modes?",
    a: "Standard mode draws from a fixed difficulty distribution (for example, 30% Easy, 40% Medium, 30% Hard). Adaptive mode starts at a baseline difficulty and dynamically selects harder or easier follow-up questions based on your responses, weighting final scores by item difficulty.",
  },
  {
    q: "Are Personality Assessment results clinical psychological diagnoses?",
    a: "No. All twelve personality inventories (including Big Five, Work Style, Leadership, Stress Resilience, Creativity, Learning Style, and Emotional Intelligence) are non-clinical self-assessment tools using Likert-scale reflection statements normalized to 0–100 indicators. They are intended solely for personal insight and workplace communication.",
  },
  {
    q: "What happens if my network disconnects briefly during an examination?",
    a: "Every answer selection is autosaved to the backend immediately. As long as the server-side countdown timer has not expired and your exam policy permits resumption, you can reload and continue directly from your saved state.",
  },
];

export function LandingPage() {
  const [openFaq, setOpenFaq] = useState<number | null>(0);
  const { data: stats } = useQuery({
    queryKey: ["public-stats"],
    queryFn: () => apiRequest<PublicStats>("/assessments/public/stats", { skipAuth: true }),
    retry: 1,
  });

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900">
      <Navbar />

      {/* Hero Section */}
      <section className="border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 sm:py-22 lg:px-8">
          <div className="grid grid-cols-1 items-center gap-12 lg:grid-cols-12">
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.35 }}
              className="lg:col-span-7 space-y-6"
            >
              <div className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700">
                <ShieldCheck className="h-3.5 w-3.5 text-blue-700" />
                Server-Authoritative Timing · Mandatory Camera &amp; Voice Guard · Shareable Links
              </div>
              <h1 className="text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl lg:text-[42px] lg:leading-[1.15]">
                Precision Knowledge, IQ &amp; Personality Assessments Built for Trust
              </h1>
              <p className="max-w-2xl text-base text-slate-600 leading-relaxed sm:text-lg">
                QUIZVERSE unifies adaptive cognitive testing, non-clinical behavioral profiling, and transparent
                computer-vision proctoring inside a secure, responsive assessment workspace.
              </p>
              <div className="flex flex-wrap items-center gap-3 pt-1">
                <Link
                  to="/register"
                  className="inline-flex items-center gap-2 rounded-lg bg-blue-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-800 transition-colors shadow-sm"
                >
                  Start an Assessment
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <a
                  href="#categories"
                  className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-5 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 transition-colors"
                >
                  Explore Assessment Modules
                </a>
              </div>
            </motion.div>

            {/* Clean Architectural Summary Card */}
            <div className="lg:col-span-5">
              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-6 space-y-4">
                <div className="flex items-center justify-between border-b border-slate-200 pb-3">
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Examination Engine Integrity
                  </span>
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700 border border-emerald-200">
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-600" />
                    Server-Verified
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-3 text-sm">
                  <div className="rounded-xl border border-slate-200 bg-white p-3.5">
                    <Clock className="h-4 w-4 text-blue-700 mb-1.5" />
                    <p className="font-semibold text-slate-900">Server Timers</p>
                    <p className="text-xs text-slate-500 mt-0.5">Auto-submit enforcement &amp; resume recovery</p>
                  </div>
                  <div className="rounded-xl border border-slate-200 bg-white p-3.5">
                    <Sliders className="h-4 w-4 text-blue-700 mb-1.5" />
                    <p className="font-semibold text-slate-900">Adaptive Mode</p>
                    <p className="text-xs text-slate-500 mt-0.5">Difficulty routing &amp; weighted scoring</p>
                  </div>
                  <div className="rounded-xl border border-slate-200 bg-white p-3.5">
                    <Camera className="h-4 w-4 text-blue-700 mb-1.5" />
                    <p className="font-semibold text-slate-900">Camera &amp; Voice Guard</p>
                    <p className="text-xs text-slate-500 mt-0.5">Live face-presence lock &amp; speech detection</p>
                  </div>
                  <div className="rounded-xl border border-slate-200 bg-white p-3.5">
                    <BarChart2 className="h-4 w-4 text-blue-700 mb-1.5" />
                    <p className="font-semibold text-slate-900">Share Links &amp; PDFs</p>
                    <p className="text-xs text-slate-500 mt-0.5">Invite links, radar profiles &amp; exports</p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Platform Statistics */}
      <section className="border-b border-slate-200 bg-slate-50">
        <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
          <div className="grid grid-cols-2 gap-6 md:grid-cols-4">
            {[
              { label: "Verified Seed Questions", value: stats ? `${stats.verified_questions}+` : "273+" },
              { label: "Knowledge & IQ Domains", value: stats ? String(stats.subcategories_count) : "21" },
              { label: "Personality Frameworks", value: stats ? String(stats.personality_frameworks) : "12" },
              { label: "Completed Assessments", value: stats ? String(stats.assessments_completed) : "Live" },
            ].map((s) => (
              <div key={s.label} className="rounded-xl border border-slate-200 bg-white px-5 py-4">
                <p className="font-mono text-2xl font-bold text-slate-900 tabular-nums">{s.value}</p>
                <p className="mt-1 text-xs font-medium text-slate-500">{s.label}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Two Major Assessment Categories */}
      <section id="categories" className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="max-w-2xl">
          <p className="text-xs font-semibold uppercase tracking-wider text-blue-700">Assessment Architecture</p>
          <h2 className="mt-2 text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
            Two Distinct Evaluation Methodologies
          </h2>
          <p className="mt-2 text-sm text-slate-600 leading-relaxed">
            Objective right-or-wrong knowledge &amp; IQ testing is strictly separated from self-reported behavioral profiling.
          </p>
        </div>

        <div className="mt-10 grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-7 flex flex-col justify-between">
            <div>
              <div className="inline-flex h-10 w-10 items-center justify-center rounded-lg bg-blue-50 text-blue-700 border border-blue-100">
                <Brain className="h-5 w-5" />
              </div>
              <h3 className="mt-4 text-xl font-semibold text-slate-900">1. General Knowledge &amp; IQ Assessment</h3>
              <p className="mt-2 text-sm text-slate-600 leading-relaxed">
                Timed cognitive evaluations covering 11 General Knowledge disciplines and 10 Logical, Numerical,
                Spatial, and Pattern Reasoning domains across 7 interactive question formats.
              </p>
              <ul className="mt-5 space-y-2 text-sm text-slate-700">
                <li className="flex items-center gap-2"><CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" /> Single-choice, Multi-select, Numerical, Sequence &amp; Visual SVG tasks</li>
                <li className="flex items-center gap-2"><CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" /> Per-session question &amp; option randomization</li>
                <li className="flex items-center gap-2"><CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" /> Optional real-time Adaptive Difficulty calibration</li>
              </ul>
            </div>
            <div className="mt-6 pt-5 border-t border-slate-100">
              <Link to="/register" className="inline-flex items-center gap-1.5 text-sm font-semibold text-blue-700 hover:text-blue-800">
                Configure a Knowledge/IQ Exam <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-7 flex flex-col justify-between">
            <div>
              <div className="inline-flex h-10 w-10 items-center justify-center rounded-lg bg-slate-100 text-slate-800 border border-slate-200">
                <Compass className="h-5 w-5" />
              </div>
              <h3 className="mt-4 text-xl font-semibold text-slate-900">2. Personality &amp; Behavioral Assessment</h3>
              <p className="mt-2 text-sm text-slate-600 leading-relaxed">
                Twelve structured 7-point &amp; 5-point Likert self-reflection modules—spanning Big Five, Work Style, Leadership,
                Communication, Decision-Making, Emotional Intelligence, Career Interest, Teamwork, Learning Preference,
                Stress Resilience, Creativity, and Conflict Negotiation.
              </p>
              <ul className="mt-5 space-y-2 text-sm text-slate-700">
                <li className="flex items-center gap-2"><CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" /> Reverse-scored statement balancing &amp; 0–100 trait normalization</li>
                <li className="flex items-center gap-2"><CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" /> Radar profile, work preferences &amp; development insights</li>
                <li className="flex items-center gap-2"><CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" /> Clear non-clinical disclosure—never scored as pass/fail</li>
              </ul>
            </div>
            <div className="mt-6 pt-5 border-t border-slate-100">
              <Link to="/register" className="inline-flex items-center gap-1.5 text-sm font-semibold text-blue-700 hover:text-blue-800">
                Explore Personality Profiles <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Difficulty Tiers */}
      <section className="border-y border-slate-200 bg-white py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <h2 className="text-2xl font-bold tracking-tight text-slate-900">Calibrated Difficulty Tiers</h2>
          <p className="mt-2 text-sm text-slate-600">Select a single tier, balanced distribution (30% / 40% / 30%), or adaptive progression.</p>
          <div className="mt-8 grid grid-cols-1 gap-5 md:grid-cols-3">
            {[
              {
                tier: "Easy",
                weight: "1.0x Weight",
                badge: "bg-emerald-50 text-emerald-800 border-emerald-200",
                desc: "Fundamental domain recall, single-step arithmetic, and direct conceptual validation suitable for baseline checks.",
              },
              {
                tier: "Medium",
                weight: "1.35x Weight",
                badge: "bg-blue-50 text-blue-800 border-blue-200",
                desc: "Multi-step logical deductions, applied science/computing concepts, and structured comparative analysis.",
              },
              {
                tier: "Hard",
                weight: "1.75x Weight",
                badge: "bg-amber-50 text-amber-800 border-amber-200",
                desc: "Complex analytical puzzles, base-rate reasoning, 3D spatial transformations, and deeper interdisciplinary trivia.",
              },
            ].map((d) => (
              <div key={d.tier} className="rounded-xl border border-slate-200 bg-slate-50 p-6">
                <div className="flex items-center justify-between">
                  <span className="text-base font-semibold text-slate-900">{d.tier}</span>
                  <span className={`rounded-md border px-2.5 py-0.5 text-xs font-medium ${d.badge}`}>{d.weight}</span>
                </div>
                <p className="mt-3 text-sm text-slate-600 leading-relaxed">{d.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <h2 className="text-2xl font-bold tracking-tight text-slate-900">How the Assessment Workflow Operates</h2>
        <div className="mt-8 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { step: "01", title: "Configure & Consent", desc: "Choose category, subcategory, difficulty, timing, and review proctoring disclosure." },
            { step: "02", title: "Device & Face Check", desc: "Verify camera availability, lighting, and single-face framing before the exam clock starts." },
            { step: "03", title: "Timed Execution", desc: "Work in distraction-free fullscreen mode with automatic answer saving and adaptive routing." },
            { step: "04", title: "Server Analytics & PDF", desc: "Review topic accuracy, weighted scores, radar charts, and export official PDF reports." },
          ].map((item) => (
            <div key={item.step} className="rounded-xl border border-slate-200 bg-white p-5">
              <span className="font-mono text-xs font-semibold text-blue-700">STEP {item.step}</span>
              <h3 className="mt-2 text-base font-semibold text-slate-900">{item.title}</h3>
              <p className="mt-1.5 text-sm text-slate-600 leading-relaxed">{item.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Security & Proctoring Transparency */}
      <section id="security" className="border-y border-slate-200 bg-slate-900 py-16 text-slate-100">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid grid-cols-1 gap-10 lg:grid-cols-12 items-center">
            <div className="lg:col-span-6 space-y-4">
              <div className="inline-flex items-center gap-2 rounded-full border border-slate-700 bg-slate-800 px-3 py-1 text-xs font-medium text-blue-300">
                <Lock className="h-3.5 w-3.5" />
                Layered Integrity &amp; Ephemeral Vision Processing
              </div>
              <h2 className="text-2xl font-bold tracking-tight sm:text-3xl">
                Transparent Proctoring Without Hidden Surveillance
              </h2>
              <p className="text-sm text-slate-300 leading-relaxed">
                QUIZVERSE combines browser visibility &amp; fullscreen monitoring with an independent Python OpenCV and
                MediaPipe pipeline. Candidate frames are analyzed transiently in memory for face count, camera
                obstruction, head orientation, and optional visible-device detection—never saved as raw video by default.
              </p>
              <p className="text-xs text-slate-400 leading-relaxed border-l-2 border-slate-700 pl-3">
                Honest technical scope: Browser controls deter casual interference but do not replace an OS kiosk;
                proctoring risk scores trigger human review rather than single-event guilt determinations.
              </p>
            </div>
            <div className="lg:col-span-6 grid grid-cols-1 sm:grid-cols-2 gap-4">
              {[
                { title: "Argon2id + Rotating JWT", body: "Salted Argon2id credentials, short-lived JWTs, refresh reuse detection, and account lockout." },
                { title: "Zero Answer Key Leakage", body: "Correct answers and explanations remain strictly server-side during active exams." },
                { title: "Weighted Risk Scoring", body: "Configurable weights with cooldown deduplication and time decay (0–100 risk tiers)." },
                { title: "Admin WebSocket Console", body: "Real-time telemetry updates, violation timelines, and immutable review audit trails." },
              ].map((card) => (
                <div key={card.title} className="rounded-xl border border-slate-800 bg-slate-800/60 p-4">
                  <h3 className="text-sm font-semibold text-white">{card.title}</h3>
                  <p className="mt-1.5 text-xs text-slate-300 leading-relaxed">{card.body}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* FAQ */}
      <section id="faq" className="mx-auto max-w-4xl px-4 py-16 sm:px-6 lg:px-8 w-full">
        <h2 className="text-2xl font-bold tracking-tight text-slate-900 text-center">Frequently Asked Questions</h2>
        <div className="mt-8 space-y-3">
          {FAQS.map((item, idx) => (
            <div key={item.q} className="rounded-xl border border-slate-200 bg-white">
              <button
                type="button"
                onClick={() => setOpenFaq(openFaq === idx ? null : idx)}
                className="flex w-full items-center justify-between px-5 py-4 text-left text-sm font-semibold text-slate-900"
              >
                <span>{item.q}</span>
                <ChevronDown className={`h-4 w-4 text-slate-500 transition-transform ${openFaq === idx ? "rotate-180" : ""}`} />
              </button>
              {openFaq === idx && (
                <div className="border-t border-slate-100 px-5 py-3.5 text-sm text-slate-600 leading-relaxed">
                  {item.a}
                </div>
              )}
            </div>
          ))}
        </div>
      </section>

      <Footer />
    </div>
  );
}
