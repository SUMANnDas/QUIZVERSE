import React, { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { CheckCircle2, ShieldAlert } from "lucide-react";
import { Navbar } from "../components/Navbar";
import { ApiError, apiRequest } from "../services/api";

export function VerifyEmailPage() {
  const [params] = useSearchParams();
  const initialToken = params.get("token") || "";
  const [token, setToken] = useState(initialToken);
  const [status, setStatus] = useState<"idle" | "verifying" | "success" | "error">(
    initialToken ? "verifying" : "idle"
  );
  const [message, setMessage] = useState<string>("");

  const runVerify = async (tok: string) => {
    setStatus("verifying");
    try {
      const res = await apiRequest<{ message: string }>("/auth/verify-email", {
        method: "POST",
        skipAuth: true,
        body: JSON.stringify({ token: tok }),
      });
      setStatus("success");
      setMessage(res.message);
    } catch (err) {
      setStatus("error");
      setMessage(err instanceof ApiError ? err.message : "Verification failed.");
    }
  };

  useEffect(() => {
    if (initialToken) {
      void runVerify(initialToken);
    }
  }, [initialToken]);

  const handleManualSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (token.trim()) void runVerify(token.trim());
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      <Navbar />
      <main className="flex flex-1 items-center justify-center px-4 py-12">
        <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-sm text-center space-y-4">
          {status === "verifying" && <p className="text-sm text-slate-600">Verifying your email token...</p>}
          {status === "success" && (
            <>
              <CheckCircle2 className="mx-auto h-10 w-10 text-emerald-600" />
              <h1 className="text-xl font-bold text-slate-900">Email Verified</h1>
              <p className="text-sm text-slate-600">{message}</p>
              {sessionStorage.getItem("qv_pending_invite") && (
                <p className="rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-xs font-medium text-blue-900">
                  Sign in below to return directly to your shared examination invite.
                </p>
              )}
              <Link
                to="/login"
                className="inline-block rounded-lg bg-blue-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-800"
              >
                Sign in to Continue
              </Link>
            </>
          )}
          {(status === "idle" || status === "error") && (
            <>
              {status === "error" && (
                <div className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-left text-sm text-rose-800">
                  <ShieldAlert className="h-4 w-4 shrink-0" />
                  <span>{message}</span>
                </div>
              )}
              <h1 className="text-xl font-bold text-slate-900">Verify Email Address</h1>
              <form onSubmit={handleManualSubmit} className="space-y-3 text-left">
                <label className="block text-xs font-semibold uppercase text-slate-500">Verification Token</label>
                <input
                  type="text"
                  required
                  value={token}
                  onChange={(e) => setToken(e.target.value)}
                  placeholder="Paste verification token"
                  className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 font-mono text-xs"
                />
                <button
                  type="submit"
                  className="w-full rounded-lg bg-blue-700 py-2.5 text-sm font-semibold text-white hover:bg-blue-800"
                >
                  Verify Account
                </button>
              </form>
            </>
          )}
        </div>
      </main>
    </div>
  );
}
