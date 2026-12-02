import React, { useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, MailCheck } from "lucide-react";
import { Navbar } from "../components/Navbar";
import { ApiError, apiRequest } from "../services/api";
import type { RegisterResponse } from "../types";

export function RegisterPage() {
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<RegisterResponse | null>(null);

  const checks = [
    { label: "At least 10 characters", ok: password.length >= 10 },
    { label: "Uppercase & lowercase letters", ok: /[A-Z]/.test(password) && /[a-z]/.test(password) },
    { label: "Number & special character", ok: /\d/.test(password) && /[^A-Za-z0-9]/.test(password) },
  ];

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      const res = await apiRequest<RegisterResponse>("/auth/register", {
        method: "POST",
        skipAuth: true,
        body: JSON.stringify({ full_name: fullName, email, password }),
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Registration failed. Please check your details.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      <Navbar />
      <main className="flex flex-1 items-center justify-center px-4 py-12">
        <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
          {!result ? (
            <>
              <h1 className="text-xl font-bold text-slate-900">Create your QUIZVERSE account</h1>
              <p className="mt-1 text-sm text-slate-600">Access knowledge examinations, IQ benchmarks, and personality tools.</p>

              {error && (
                <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-800">
                  {error}
                </div>
              )}

              <form onSubmit={handleSubmit} className="mt-6 space-y-4">
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">Full Name</label>
                  <input
                    type="text"
                    required
                    minLength={2}
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Alex Morgan"
                    className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-100"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">Email Address</label>
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="alex@company.com"
                    className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-100"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">Password</label>
                  <input
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-100"
                  />
                  <div className="mt-2 space-y-1">
                    {checks.map((c) => (
                      <div key={c.label} className={`flex items-center gap-1.5 text-xs ${c.ok ? "text-emerald-700" : "text-slate-400"}`}>
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        <span>{c.label}</span>
                      </div>
                    ))}
                  </div>
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">Confirm Password</label>
                  <input
                    type="password"
                    required
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-100"
                  />
                </div>

                <button
                  type="submit"
                  disabled={submitting}
                  className="w-full rounded-lg bg-blue-700 py-2.5 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60 transition-colors"
                >
                  {submitting ? "Creating account..." : "Create Account"}
                </button>
              </form>
              <p className="mt-6 text-center text-sm text-slate-600">
                Already registered?{" "}
                <Link to="/login" className="font-semibold text-blue-700 hover:underline">Sign in</Link>
              </p>
            </>
          ) : (
            <div className="space-y-4 text-center">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
                <MailCheck className="h-6 w-6" />
              </div>
              <h2 className="text-lg font-bold text-slate-900">Verify your email</h2>
              <p className="text-sm text-slate-600">{result.message}</p>
              {result.dev_verification_token && (
                <div className="rounded-lg border border-blue-200 bg-blue-50 p-3 text-left text-xs text-blue-900 space-y-2">
                  <p className="font-semibold">Local Development Outbox Verification:</p>
                  <Link
                    to={`/verify-email?token=${encodeURIComponent(result.dev_verification_token)}`}
                    className="inline-block rounded-md bg-blue-700 px-3 py-1.5 font-semibold text-white hover:bg-blue-800"
                  >
                    Verify Email Now
                  </Link>
                </div>
              )}
              <div className="pt-2 space-y-1.5">
                {sessionStorage.getItem("qv_pending_invite") && (
                  <p className="text-xs font-medium text-emerald-700">
                    After verifying and signing in, you will be returned to your shared exam invite.
                  </p>
                )}
                <Link to="/login" className="text-sm font-semibold text-blue-700 hover:underline">
                  Proceed to Sign in
                </Link>
              </div>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
