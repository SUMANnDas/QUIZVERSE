import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider } from "./context/AuthContext";
import { ToastProvider } from "./context/ToastContext";
import { ProtectedRoute } from "./routes/ProtectedRoute";
import { LandingPage } from "./pages/LandingPage";
import { RegisterPage } from "./pages/RegisterPage";
import { LoginPage } from "./pages/LoginPage";
import { VerifyEmailPage } from "./pages/VerifyEmailPage";
import { ForgotResetPasswordPage } from "./pages/ForgotResetPasswordPage";
import { UserDashboardPage } from "./pages/UserDashboardPage";
import { AssessmentSelectionPage } from "./pages/AssessmentSelectionPage";
import { AssessmentConfigPage } from "./pages/AssessmentConfigPage";
import { PreExamCheckPage } from "./pages/PreExamCheckPage";
import { LiveExamPage } from "./pages/LiveExamPage";
import { PersonalityExamPage } from "./pages/PersonalityExamPage";
import { ExamResultPage } from "./pages/ExamResultPage";
import { PersonalityReportPage } from "./pages/PersonalityReportPage";
import { UserProfilePage } from "./pages/UserProfilePage";
import { AssessmentHistoryPage } from "./pages/AssessmentHistoryPage";
import { AdminDashboardPage } from "./pages/AdminDashboardPage";
import { AdminQuestionsPage } from "./pages/AdminQuestionsPage";
import { AdminUsersPage } from "./pages/AdminUsersPage";
import { AdminAssessmentsPage } from "./pages/AdminAssessmentsPage";
import { AdminLiveProctoringPage } from "./pages/AdminLiveProctoringPage";
import { AdminSettingsPage } from "./pages/AdminSettingsPage";
import { SharedExamInvitePage } from "./pages/SharedExamInvitePage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { staleTime: 15_000, retry: 1 },
  },
});

export function AppRoutes() {
  return (
    <Routes>
      {/* Public Routes */}
      <Route path="/" element={<LandingPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/verify-email" element={<VerifyEmailPage />} />
      <Route path="/forgot-password" element={<ForgotResetPasswordPage mode="forgot" />} />
      <Route path="/reset-password" element={<ForgotResetPasswordPage mode="reset" />} />
      <Route path="/invite/:shareCode" element={<SharedExamInvitePage />} />

      {/* Authenticated Learner Routes */}
      <Route path="/dashboard" element={<ProtectedRoute><UserDashboardPage /></ProtectedRoute>} />
      <Route path="/assessments" element={<ProtectedRoute><AssessmentSelectionPage /></ProtectedRoute>} />
      <Route path="/configure-exam" element={<ProtectedRoute><AssessmentConfigPage /></ProtectedRoute>} />
      <Route path="/pre-exam" element={<ProtectedRoute><PreExamCheckPage /></ProtectedRoute>} />
      <Route path="/exam/:sessionId" element={<ProtectedRoute><LiveExamPage /></ProtectedRoute>} />
      <Route path="/results/:sessionId" element={<ProtectedRoute><ExamResultPage /></ProtectedRoute>} />
      <Route path="/personality/:sessionId" element={<ProtectedRoute><PersonalityExamPage /></ProtectedRoute>} />
      <Route path="/personality/report/:sessionId" element={<ProtectedRoute><PersonalityReportPage /></ProtectedRoute>} />
      <Route path="/profile" element={<ProtectedRoute><UserProfilePage /></ProtectedRoute>} />
      <Route path="/history" element={<ProtectedRoute><AssessmentHistoryPage /></ProtectedRoute>} />

      {/* Administrator Routes */}
      <Route path="/admin" element={<ProtectedRoute requireAdmin><AdminDashboardPage /></ProtectedRoute>} />
      <Route path="/admin/questions" element={<ProtectedRoute requireAdmin><AdminQuestionsPage /></ProtectedRoute>} />
      <Route path="/admin/users" element={<ProtectedRoute requireAdmin><AdminUsersPage /></ProtectedRoute>} />
      <Route path="/admin/assessments" element={<ProtectedRoute requireAdmin><AdminAssessmentsPage /></ProtectedRoute>} />
      <Route path="/admin/proctoring" element={<ProtectedRoute requireAdmin><AdminLiveProctoringPage /></ProtectedRoute>} />
      <Route path="/admin/settings" element={<ProtectedRoute requireAdmin><AdminSettingsPage /></ProtectedRoute>} />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <AppRoutes />
          </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </QueryClientProvider>
  );
}
