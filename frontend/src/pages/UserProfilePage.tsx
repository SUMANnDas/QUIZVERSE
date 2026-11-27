import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { DashboardLayout } from "../layouts/DashboardLayout";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { ApiError, apiRequest } from "../services/api";

interface SessionItem {
  jti: string;
  user_agent?: string | null;
  ip_address?: string | null;
  created_at: string;
  expires_at: string;
  revoked: boolean;
}

export function UserProfilePage() {
  const { user, refreshUser } = useAuth();
  const { pushToast } = useToast();
  const queryClient = useQueryClient();

  const [fullName, setFullName] = useState(user?.full_name || "");
  const [organization, setOrganization] = useState(user?.organization || "");
  const [bio, setBio] = useState(user?.bio || "");
  const [preferredDifficulty, setPreferredDifficulty] = useState(user?.preferred_difficulty || "medium");

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");

  const { data: sessions = [] } = useQuery({
    queryKey: ["auth-sessions"],
    queryFn: () => apiRequest<SessionItem[]>("/auth/sessions"),
  });

  const updateProfileMut = useMutation({
    mutationFn: () =>
      apiRequest("/auth/me", {
        method: "PUT",
        body: JSON.stringify({
          full_name: fullName,
          organization,
          bio,
          preferred_difficulty: preferredDifficulty,
        }),
      }),
    onSuccess: async () => {
      await refreshUser();
      pushToast("Profile updated", "success");
    },
    onError: (err) => pushToast(err instanceof ApiError ? err.message : "Update failed", "error"),
  });

  const changePwdMut = useMutation({
    mutationFn: () =>
      apiRequest("/auth/change-password", {
        method: "POST",
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      }),
    onSuccess: () => {
      setCurrentPassword("");
      setNewPassword("");
      pushToast("Password updated. Previous sessions revoked.", "success");
      queryClient.invalidateQueries({ queryKey: ["auth-sessions"] });
    },
    onError: (err) => pushToast(err instanceof ApiError ? err.message : "Password update failed", "error"),
  });

  const revokeMut = useMutation({
    mutationFn: (jti: string) => apiRequest(`/auth/sessions/${jti}`, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["auth-sessions"] });
      pushToast("Session revoked", "success");
    },
  });

  return (
    <DashboardLayout>
      <div className="max-w-4xl space-y-6">
        <h1 className="text-xl font-bold text-slate-900">Account Profile &amp; Security</h1>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <form
            onSubmit={(e: React.FormEvent) => {
              e.preventDefault();
              updateProfileMut.mutate();
            }}
            className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4"
          >
            <h2 className="text-sm font-semibold text-slate-900">Profile Details</h2>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Full Name</label>
              <input value={fullName} onChange={(e) => setFullName(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Organization / School</label>
              <input value={organization} onChange={(e) => setOrganization(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Preferred Default Difficulty</label>
              <select value={preferredDifficulty} onChange={(e) => setPreferredDifficulty(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white">
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Bio</label>
              <textarea rows={3} value={bio} onChange={(e) => setBio(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <button type="submit" disabled={updateProfileMut.isPending} className="rounded-lg bg-blue-700 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-800">
              Save Profile
            </button>
          </form>

          <form
            onSubmit={(e: React.FormEvent) => {
              e.preventDefault();
              changePwdMut.mutate();
            }}
            className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4"
          >
            <h2 className="text-sm font-semibold text-slate-900">Change Password</h2>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Current Password</label>
              <input type="password" required value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">New Password</label>
              <input type="password" required minLength={10} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <button type="submit" disabled={changePwdMut.isPending} className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800">
              Update Password
            </button>
          </form>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3">
          <h2 className="text-sm font-semibold text-slate-900">Active &amp; Recent Refresh Sessions</h2>
          <div className="divide-y divide-slate-100 text-xs">
            {sessions.map((s) => (
              <div key={s.jti} className="flex items-center justify-between py-3 gap-4">
                <div>
                  <p className="font-mono text-slate-800">Session {s.jti.slice(0, 12)}... · IP {s.ip_address || "unknown"}</p>
                  <p className="text-slate-500 truncate max-w-md">{s.user_agent || "Browser client"} · Created {new Date(s.created_at).toLocaleString()}</p>
                </div>
                {s.revoked ? (
                  <span className="rounded-md bg-slate-100 px-2 py-0.5 text-slate-500">Revoked</span>
                ) : (
                  <button type="button" onClick={() => revokeMut.mutate(s.jti)} className="inline-flex items-center gap-1 text-rose-600 hover:underline">
                    <Trash2 className="h-3.5 w-3.5" /> Revoke
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
