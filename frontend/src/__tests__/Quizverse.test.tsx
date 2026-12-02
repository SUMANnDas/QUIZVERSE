import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { vi } from "vitest";
import { AuthProvider } from "../context/AuthContext";
import { ToastProvider } from "../context/ToastContext";
import { LoginPage } from "../pages/LoginPage";
import { AssessmentSelectionPage } from "../pages/AssessmentSelectionPage";
import { LiveExamPage } from "../pages/LiveExamPage";
import { ExamResultPage } from "../pages/ExamResultPage";
import { UserDashboardPage } from "../pages/UserDashboardPage";
import { SharedExamInvitePage } from "../pages/SharedExamInvitePage";
import { PersonalityExamPage } from "../pages/PersonalityExamPage";

// Mock ResizeObserver for Recharts in jsdom
globalThis.ResizeObserver = class {
  observe() {}
  unobserve() {}
  disconnect() {}
};

function renderWithProviders(ui: React.ReactElement, initialEntries = ["/"]) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <ToastProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
        </AuthProvider>
      </ToastProvider>
    </QueryClientProvider>
  );
}

describe("QUIZVERSE Frontend Workflows", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("handles login form submission and token storage", async () => {
    const fetchMock = vi.fn().mockImplementation((url: string) => {
      if (url.includes("/auth/login")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              access_token: "acc-123",
              refresh_token: "ref-123",
              csrf_token: "csrf-123",
              token_type: "bearer",
              expires_in: 900,
              user: {
                id: "u1",
                full_name: "Ada Lovelace",
                email: "ada@quizverse.test",
                role: "user",
                status: "active",
                email_verified: true,
                preferred_difficulty: "medium",
                created_at: new Date().toISOString(),
              },
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          )
        );
      }
      return Promise.resolve(new Response(JSON.stringify({ items: [], unread_count: 0 }), { status: 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);

    renderWithProviders(
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/dashboard" element={<div>Dashboard Landing</div>} />
      </Routes>,
      ["/login"]
    );

    await userEvent.type(screen.getByPlaceholderText("you@example.com"), "ada@quizverse.test");
    const pwdInput = document.querySelector('input[type="password"]') as HTMLInputElement;
    await userEvent.type(pwdInput, "StrongPass!2026");
    await userEvent.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => expect(screen.getByText("Dashboard Landing")).toBeInTheDocument());
    expect(localStorage.getItem("qv_access_token")).toBe("acc-123");
  });

  it("renders assessment selection with GK/IQ templates and personality cards", async () => {
    localStorage.setItem("qv_access_token", "tok");
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation((url: string) => {
        if (url.includes("/auth/me")) {
          return Promise.resolve(new Response(JSON.stringify({ id: "u1", full_name: "Ada", email: "ada@test.com", role: "user", status: "active", email_verified: true, preferred_difficulty: "medium", created_at: new Date().toISOString() }), { status: 200 }));
        }
        if (url.includes("/assessments/catalog")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                general_knowledge_subcategories: ["Science"],
                iq_reasoning_subcategories: ["Logical Reasoning"],
                difficulty_levels: ["easy", "medium", "hard"],
                personality_assessments: [
                  { slug: "big_five", title: "Big Five Personality Assessment", description: "Five traits", dimensions: ["Openness"], item_count: 10, disclaimer: "Non-clinical" },
                ],
              }),
              { status: 200 }
            )
          );
        }
        if (url.includes("/assessments/")) {
          return Promise.resolve(
            new Response(
              JSON.stringify([
                {
                  id: "a1",
                  title: "Comprehensive GK Benchmark",
                  slug: "gk-bench",
                  description: "Curated GK",
                  category: "general_knowledge",
                  subcategories: ["Science"],
                  default_difficulty: "medium",
                  question_count: 15,
                  duration_minutes: 20,
                  adaptive_enabled: false,
                  difficulty_distribution: { easy: 30, medium: 40, hard: 30 },
                  show_explanations_on_submit: true,
                  allow_resume: true,
                  proctoring_policy: { enabled: true, webcam_required: false, desktop_only: false, fullscreen_required: false, max_tab_switches: 5, max_fullscreen_exits: 4, auto_submit_on_high_risk: false, high_risk_threshold: 85 },
                  is_active: true,
                },
              ]),
              { status: 200 }
            )
          );
        }
        return Promise.resolve(new Response(JSON.stringify({ items: [], unread_count: 0 }), { status: 200 }));
      })
    );

    renderWithProviders(<AssessmentSelectionPage />);
    await waitFor(() => expect(screen.getByText("Comprehensive GK Benchmark")).toBeInTheDocument());
    expect(screen.getByText("Big Five Personality Assessment")).toBeInTheDocument();
  });

  it("displays question navigation, countdown timer, and autosaves selected answer in LiveExamPage", async () => {
    localStorage.setItem("qv_access_token", "tok");
    const fetchMock = vi.fn().mockImplementation((url: string, opts?: RequestInit) => {
      if (url.includes("/auth/me")) {
        return Promise.resolve(new Response(JSON.stringify({ id: "u1", full_name: "Ada", email: "ada@test.com", role: "user", status: "active", email_verified: true, preferred_difficulty: "medium", created_at: new Date().toISOString() }), { status: 200 }));
      }
      if (url.includes("/exams/s123/answers") && opts?.method === "PUT") {
        return Promise.resolve(
          new Response(JSON.stringify({ saved: true, saved_at: new Date().toISOString(), remaining_seconds: 590, current_difficulty: "medium" }), { status: 200 })
        );
      }
      if (url.includes("/exams/s123")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              session_id: "s123",
              assessment_title: "Sample Timed Exam",
              category: "general_knowledge",
              exam_mode: "standard",
              status: "in_progress",
              started_at: new Date().toISOString(),
              expires_at: new Date(Date.now() + 600_000).toISOString(),
              remaining_seconds: 600,
              total_questions: 2,
              current_difficulty: "medium",
              proctoring_policy: { enabled: false, webcam_required: false, desktop_only: false, fullscreen_required: false, max_tab_switches: 5, max_fullscreen_exits: 4, auto_submit_on_high_risk: false, high_risk_threshold: 85 },
              questions: [
                {
                  question_id: "q1",
                  statement: "Which planet is closest to the Sun?",
                  category: "general_knowledge",
                  subcategory: "Science",
                  difficulty: "easy",
                  question_type: "single_choice",
                  options: [{ id: "a", text: "Mercury" }, { id: "b", text: "Mars" }],
                  time_recommendation_sec: 45,
                  tags: [],
                },
                {
                  question_id: "q2",
                  statement: "What is 7 * 8?",
                  category: "iq_reasoning",
                  subcategory: "Mathematical Aptitude",
                  difficulty: "easy",
                  question_type: "numerical",
                  options: [],
                  time_recommendation_sec: 45,
                  tags: [],
                },
              ],
              answers: {},
            }),
            { status: 200 }
          )
        );
      }
      return Promise.resolve(new Response(JSON.stringify({}), { status: 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);

    renderWithProviders(
      <Routes>
        <Route path="/exam/:sessionId" element={<LiveExamPage />} />
      </Routes>,
      ["/exam/s123"]
    );

    await waitFor(() => expect(screen.getByText("Which planet is closest to the Sun?")).toBeInTheDocument());
    expect(screen.getByTestId("exam-timer")).toHaveTextContent("10:00");

    await userEvent.click(screen.getByRole("button", { name: /Mercury/i }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining("/exams/s123/answers"), expect.objectContaining({ method: "PUT" })));

    await userEvent.click(screen.getByRole("button", { name: /Next Question/i }));
    expect(screen.getByText("What is 7 * 8?")).toBeInTheDocument();
  });

  it("renders Examination Result Scorecard and Dashboard KPIs", async () => {
    localStorage.setItem("qv_access_token", "tok");
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation((url: string) => {
        if (url.includes("/auth/me")) {
          return Promise.resolve(new Response(JSON.stringify({ id: "u1", full_name: "Ada", email: "ada@test.com", role: "user", status: "active", email_verified: true, preferred_difficulty: "medium", created_at: new Date().toISOString() }), { status: 200 }));
        }
        if (url.includes("/exams/s123/result")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                result_id: "r1",
                session_id: "s123",
                assessment_title: "IQ Benchmark",
                category: "iq_reasoning",
                exam_mode: "adaptive",
                total_questions: 5,
                correct_count: 4,
                incorrect_count: 1,
                unanswered_count: 0,
                raw_score: 5.2,
                max_score: 6.2,
                weighted_score_pct: 83.9,
                accuracy_pct: 80.0,
                time_taken_sec: 120,
                avg_time_per_question_sec: 24,
                category_breakdown: [{ name: "Logical Reasoning", total: 5, correct: 4, accuracy_pct: 80 }],
                difficulty_breakdown: [{ name: "Medium", total: 5, correct: 4, accuracy_pct: 80 }],
                strengths: ["Logical Reasoning"],
                weaknesses: [],
                improvement_suggestions: ["Great work!"],
                review_status: "approved",
                proctoring_risk_score: 0,
                proctoring_risk_level: "normal",
                show_explanations: true,
                question_breakdown: [],
                submitted_at: new Date().toISOString(),
              }),
              { status: 200 }
            )
          );
        }
        if (url.includes("/analytics/dashboard")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                total_assessments_completed: 4,
                total_knowledge_exams: 3,
                total_personality_profiles: 1,
                average_score: 82.5,
                best_score: 95.0,
                score_trend: [],
                category_mastery: [],
                recent_history: [],
                personality_profiles: [],
                achievements: [],
                recommendations: [],
              }),
              { status: 200 }
            )
          );
        }
        return Promise.resolve(new Response(JSON.stringify({ items: [], unread_count: 0 }), { status: 200 }));
      })
    );

    renderWithProviders(
      <Routes>
        <Route path="/results/:sessionId" element={<ExamResultPage />} />
      </Routes>,
      ["/results/s123"]
    );
    await waitFor(() => expect(screen.getByText("80%")).toBeInTheDocument());
    expect(screen.getByText("IQ Benchmark")).toBeInTheDocument();

    renderWithProviders(<UserDashboardPage />);
    await waitFor(() => expect(screen.getByText("82.5%")).toBeInTheDocument());
    expect(screen.getByText("95%")).toBeInTheDocument();
    expect(screen.getByText("Quick-Launch Assessment Hub")).toBeInTheDocument();
  });

  it("auto-submits and exits LiveExamPage immediately on tab switch", async () => {
    localStorage.setItem("qv_access_token", "tok");
    const fetchMock = vi.fn().mockImplementation((url: string, opts?: RequestInit) => {
      if (url.includes("/auth/me")) {
        return Promise.resolve(new Response(JSON.stringify({ id: "u1", full_name: "Ada", email: "ada@test.com", role: "user", status: "active", email_verified: true, preferred_difficulty: "medium", created_at: new Date().toISOString() }), { status: 200 }));
      }
      if (url.includes("/proctoring/browser-event") && opts?.method === "POST") {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              logged: true,
              auto_submitted: true,
              recommended_action: "auto_submit",
              warning_message: "Tab switching detected. Examination ended and auto-submitted.",
            }),
            { status: 200 }
          )
        );
      }
      if (url.includes("/exams/s999")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              session_id: "s999",
              assessment_title: "Proctored Exam",
              category: "general_knowledge",
              exam_mode: "standard",
              status: "in_progress",
              started_at: new Date().toISOString(),
              expires_at: new Date(Date.now() + 600_000).toISOString(),
              remaining_seconds: 600,
              total_questions: 1,
              current_difficulty: "medium",
              proctoring_policy: { enabled: true, webcam_required: false, desktop_only: false, fullscreen_required: false, auto_submit_on_tab_switch: true, max_camera_warnings: 3, max_tab_switches: 1, max_fullscreen_exits: 4, auto_submit_on_high_risk: false, high_risk_threshold: 85 },
              questions: [
                {
                  question_id: "q1",
                  statement: "Sample guarded question",
                  category: "general_knowledge",
                  subcategory: "Science",
                  difficulty: "easy",
                  question_type: "true_false",
                  options: [{ id: "true", text: "True" }, { id: "false", text: "False" }],
                  time_recommendation_sec: 45,
                  tags: [],
                },
              ],
              answers: {},
            }),
            { status: 200 }
          )
        );
      }
      return Promise.resolve(new Response(JSON.stringify({}), { status: 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);

    renderWithProviders(
      <Routes>
        <Route path="/exam/:sessionId" element={<LiveExamPage />} />
        <Route path="/results/:sessionId" element={<div>Exam Auto Submitted Result Page</div>} />
      </Routes>,
      ["/exam/s999"]
    );

    await waitFor(() => expect(screen.getByText("Sample guarded question")).toBeInTheDocument());
    Object.defineProperty(document, "hidden", { value: true, configurable: true });
    Object.defineProperty(document, "visibilityState", { value: "hidden", configurable: true });
    document.dispatchEvent(new Event("visibilitychange"));

    await waitFor(() => expect(screen.getByText("Exam Auto Submitted Result Page")).toBeInTheDocument());
  });

  it("locks exam when webcam presence is missing on mandatory-camera sessions", async () => {
    localStorage.setItem("qv_access_token", "tok");
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation((url: string) => {
        if (url.includes("/auth/me")) {
          return Promise.resolve(new Response(JSON.stringify({ id: "u1", full_name: "Ada", email: "ada@test.com", role: "user", status: "active", email_verified: true, preferred_difficulty: "medium", created_at: new Date().toISOString() }), { status: 200 }));
        }
        if (url.includes("/exams/scam")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                session_id: "scam",
                assessment_title: "Strict Presence Exam",
                category: "general_knowledge",
                exam_mode: "standard",
                status: "in_progress",
                started_at: new Date().toISOString(),
                expires_at: new Date(Date.now() + 600_000).toISOString(),
                remaining_seconds: 600,
                total_questions: 1,
                current_difficulty: "medium",
                proctoring_policy: {
                  enabled: true,
                  webcam_required: true,
                  require_camera_presence: true,
                  audio_monitoring_required: true,
                  max_audio_warnings: 2,
                  desktop_only: false,
                  fullscreen_required: false,
                  auto_submit_on_tab_switch: true,
                  max_camera_warnings: 3,
                  max_tab_switches: 1,
                  max_fullscreen_exits: 4,
                  auto_submit_on_high_risk: false,
                  high_risk_threshold: 85,
                },
                questions: [
                  {
                    question_id: "q1",
                    statement: "Protected Question Under Camera Lock",
                    category: "general_knowledge",
                    subcategory: "Science",
                    difficulty: "easy",
                    question_type: "true_false",
                    options: [{ id: "true", text: "True" }, { id: "false", text: "False" }],
                    time_recommendation_sec: 45,
                    tags: [],
                  },
                ],
                answers: {},
              }),
              { status: 200 }
            )
          );
        }
        return Promise.resolve(new Response(JSON.stringify({}), { status: 200 }));
      })
    );

    renderWithProviders(
      <Routes>
        <Route path="/exam/:sessionId" element={<LiveExamPage />} />
      </Routes>,
      ["/exam/scam"]
    );

    await waitFor(() => expect(screen.getByTestId("camera-presence-lock-overlay")).toBeInTheDocument());
    expect(screen.getByRole("button", { name: /Submit/i })).toBeDisabled();
  });

  it("renders SharedExamInvitePage preview and dark 7-point PersonalityExamPage controls", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation((url: string) => {
        if (url.includes("/shares/INV123")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                share_code: "INV123",
                target_kind: "question_set",
                title: "Shared Reasoning Invite",
                description: "Candidate screening link",
                category: "iq_reasoning",
                subcategories: ["Logical Reasoning"],
                preview_topics: ["Logical Reasoning"],
                difficulty: "mixed",
                question_count: 8,
                duration_minutes: 15,
                exam_mode: "standard",
                creator_name: "Proctor Admin",
                proctoring_policy: {
                  enabled: true,
                  webcam_required: true,
                  require_camera_presence: true,
                  audio_monitoring_required: true,
                  max_audio_warnings: 2,
                  desktop_only: false,
                  fullscreen_required: true,
                  max_tab_switches: 1,
                  max_fullscreen_exits: 4,
                  auto_submit_on_high_risk: false,
                  high_risk_threshold: 85,
                },
                attempt_count: 0,
                is_active: true,
              }),
              { status: 200 }
            )
          );
        }
        if (url.includes("/auth/me")) {
          return Promise.resolve(new Response(JSON.stringify({ id: "u1", full_name: "Ada", email: "ada@test.com", role: "user", status: "active", email_verified: true, preferred_difficulty: "medium", created_at: new Date().toISOString() }), { status: 200 }));
        }
        if (url.includes("/personality/ps1")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                session_id: "ps1",
                assessment_type: "big_five",
                title: "Big Five Personality Assessment",
                description: "Explore five personality dimensions.",
                disclaimer: "Non-clinical self-reflection.",
                status: "in_progress",
                scale_points: 7,
                items: [
                  {
                    item_id: "bf1",
                    statement: "I enjoy exploring unfamiliar abstract ideas.",
                    trait: "Openness",
                    assessment_type: "big_five",
                  },
                ],
                responses: {},
                context_tags: {},
                flagged_items: [],
                started_at: new Date().toISOString(),
              }),
              { status: 200 }
            )
          );
        }
        return Promise.resolve(new Response(JSON.stringify({}), { status: 200 }));
      })
    );

    renderWithProviders(
      <Routes>
        <Route path="/invite/:shareCode" element={<SharedExamInvitePage />} />
      </Routes>,
      ["/invite/INV123"]
    );

    await waitFor(() => expect(screen.getByText("Shared Reasoning Invite")).toBeInTheDocument());
    expect(screen.getByText(/Prepared by/i)).toBeInTheDocument();
    expect(screen.getByText("Proctor Admin")).toBeInTheDocument();

    localStorage.setItem("qv_access_token", "tok");
    renderWithProviders(
      <Routes>
        <Route path="/personality/:sessionId" element={<PersonalityExamPage />} />
      </Routes>,
      ["/personality/ps1"]
    );

    await waitFor(() => expect(screen.getByText("I enjoy exploring unfamiliar abstract ideas.")).toBeInTheDocument());
    expect(screen.getByRole("button", { name: /Slightly Agree/i })).toBeInTheDocument();
  });
});
