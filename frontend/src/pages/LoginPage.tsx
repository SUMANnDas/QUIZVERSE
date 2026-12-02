import React, { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Navbar } from "../components/Navbar";
import { useAuth } from "../context/AuthContext";
import { ApiError, apiRequest } from "../services/api";

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from;

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [resendInfo, setResendInfo] = useState<string | null>(null);
  const [devToken, setDevToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setResendInfo(null);
    setLoading(true);
    try {
      const user = await login(email, password);
      const pendingInvite = sessionStorage.getItem("qv_pending_invite");
      if (pendingInvite && pendingInvite.startsWith("/invite/")) {
        sessionStorage.removeItem("qv_pending_invite");
        navigate(pendingInvite, { replace: true });
      } else if (from) {
        navigate(from, { replace: true });
      } else {
        navigate(user.role === "admin" ? "/admin" : "/dashboard", { replace: true });
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to sign in.");
    } finally {
      setLoading(false);
    }
  };

  const handleResendVerification = async () => {
    if (!email) return;
    const res = await apiRequest<{ message: string; dev_verification_token?: string }>("/auth/resend-verification", {
      method: "POST",
      skipAuth: true,
      body: JSON.stringify({ email }),
    });
    setResendInfo(res.message);
    if (res.dev_verification_token) setDevToken(res.dev_verification_token);
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      <Navbar />
      <main className="flex flex-1 items-center justify-center px-4 py-12">
        <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
          <h1 className="text-xl font-bold text-slate-900">Sign in to QUIZVERSE</h1>
          <p className="mt-1 text-sm text-slate-600">Enter your credentials to access your assessment workspace.</p>

          {error && (
            <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-800 space-y-1.5">
              <p>{error}</p>
              {error.toLowerCase().includes("not verified") && (
                <button
                  type="button"
                  onClick={handleResendVerification}
                  className="text-xs font-semibold text-blue-700 underline"
                >
                  Resend verification email
                </button>
              )}
            </div>
          )}

          {resendInfo && (
            <div className="mt-3 rounded-lg border border-blue-200 bg-blue-50 p-3 text-xs text-blue-900">
              <p>{resendInfo}</p>
              {devToken && (
                <Link
                  to={`/verify-email?token=${encodeURIComponent(devToken)}`}
                  className="mt-1.5 inline-block font-semibold underline"
                >
                  Verify Email Now
                </Link>
              )}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">Email Address</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-100"
              />
            </div>
            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600">Password</label>
                <Link to="/forgot-password" className="text-xs font-medium text-blue-700 hover:underline">
                  Forgot password?
                </Link>
              </div>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-100"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-lg bg-blue-700 py-2.5 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60 transition-colors"
            >
              {loading ? "Signing in..." : "Sign in"}
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-slate-600">
            New to QUIZVERSE?{" "}
            <Link to="/register" className="font-semibold text-blue-700 hover:underline">Create an account</Link>
          </p>
        </div>
      </main>
    </div>
  );
}
