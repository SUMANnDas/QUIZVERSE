import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { DashboardLayout } from "../layouts/DashboardLayout";
import { useToast } from "../context/ToastContext";
import { ApiError, apiRequest } from "../services/api";
import type { User } from "../types";

export function AdminUsersPage() {
  const { pushToast } = useToast();
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [selectedUserId, setSelectedUserId] = useState<string | null>(null);

  const { data } = useQuery({
    queryKey: ["admin-users", search],
    queryFn: () => {
      const qs = new URLSearchParams({ page: "1", page_size: "50" });
      if (search) qs.set("search", search);
      return apiRequest<{ items: User[]; total: number }>(`/admin/users?${qs.toString()}`);
    },
  });

  const { data: userHistory } = useQuery({
    queryKey: ["admin-user-history", selectedUserId],
    queryFn: () =>
      apiRequest<{
        examination_results: { id: string; assessment_title: string; accuracy_pct: number; submitted_at: string }[];
        personality_profiles: { id: string; title: string; created_at: string }[];
      }>(`/admin/users/${selectedUserId}/history`),
    enabled: Boolean(selectedUserId),
  });

  const statusMut = useMutation({
    mutationFn: ({ id, status }: { id: string; status: "active" | "suspended" }) =>
      apiRequest(`/admin/users/${id}/status`, { method: "PATCH", body: JSON.stringify({ status }) }),
    onSuccess: () => {
      pushToast("User status updated", "success");
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    },
    onError: (err) => pushToast(err instanceof ApiError ? err.message : "Failed", "error"),
  });

  const roleMut = useMutation({
    mutationFn: ({ id, role }: { id: string; role: "user" | "admin" }) =>
      apiRequest(`/admin/users/${id}/role`, { method: "PATCH", body: JSON.stringify({ role }) }),
    onSuccess: () => {
      pushToast("User role updated", "success");
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    },
    onError: (err) => pushToast(err instanceof ApiError ? err.message : "Failed", "error"),
  });

  return (
    <DashboardLayout variant="admin">
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold text-slate-900">User Management</h1>
            <p className="text-sm text-slate-600">Manage account status, role permissions, and inspect assessment histories.</p>
          </div>
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by name or email..."
            className="w-64 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
          />
        </div>

        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">User</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Verified</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(data?.items || []).map((u) => (
                <tr key={u.id}>
                  <td className="px-4 py-3">
                    <p className="font-semibold text-slate-900">{u.full_name}</p>
                    <p className="text-slate-500">{u.email}</p>
                  </td>
                  <td className="px-4 py-3">
                    <select
                      value={u.role}
                      onChange={(e) => roleMut.mutate({ id: u.id, role: e.target.value as "user" | "admin" })}
                      className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                    >
                      <option value="user">user</option>
                      <option value="admin">admin</option>
                    </select>
                  </td>
                  <td className="px-4 py-3 capitalize">
                    <span className={`rounded px-2 py-0.5 font-medium ${
                      u.status === "active" ? "bg-emerald-50 text-emerald-700" :
                      u.status === "suspended" ? "bg-rose-50 text-rose-700" : "bg-amber-50 text-amber-800"
                    }`}>
                      {u.status.replace(/_/g, " ")}
                    </span>
                  </td>
                  <td className="px-4 py-3">{u.email_verified ? "Yes" : "Pending"}</td>
                  <td className="px-4 py-3 text-right space-x-3">
                    <button onClick={() => setSelectedUserId(u.id)} className="font-semibold text-blue-700 hover:underline">
                      History
                    </button>
                    {u.status === "suspended" ? (
                      <button onClick={() => statusMut.mutate({ id: u.id, status: "active" })} className="font-semibold text-emerald-700 hover:underline">
                        Activate
                      </button>
                    ) : (
                      <button onClick={() => statusMut.mutate({ id: u.id, status: "suspended" })} className="font-semibold text-rose-600 hover:underline">
                        Suspend
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {selectedUserId && userHistory && (
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-900">User Assessment History</h2>
              <button onClick={() => setSelectedUserId(null)} className="text-xs text-slate-500 hover:underline">Close</button>
            </div>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 text-xs">
              <div>
                <p className="font-semibold text-slate-700 mb-2">Examinations ({userHistory.examination_results.length})</p>
                {userHistory.examination_results.map((e) => (
                  <div key={e.id} className="flex justify-between border-b border-slate-100 py-1.5">
                    <span>{e.assessment_title}</span>
                    <span className="font-mono font-semibold">{e.accuracy_pct}%</span>
                  </div>
                ))}
              </div>
              <div>
                <p className="font-semibold text-slate-700 mb-2">Personality Profiles ({userHistory.personality_profiles.length})</p>
                {userHistory.personality_profiles.map((p) => (
                  <div key={p.id} className="flex justify-between border-b border-slate-100 py-1.5">
                    <span>{p.title}</span>
                    <span className="text-slate-500">{new Date(p.created_at).toLocaleDateString()}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </DashboardLayout>
  );
}
