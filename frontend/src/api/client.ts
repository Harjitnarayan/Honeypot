import type {
  Approval,
  AuditEntry,
  AuditVerifyResult,
  CaseItem,
  ConnectorInfo,
  User,
} from "../types";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

const TOKEN_KEY = "hp_access_token";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) headers.Authorization = `Bearer ${token}`;

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body.detail) detail = String(body.detail);
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export const api = {
  login: (email: string, password: string) =>
    request<{ access_token: string; user: User }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  me: () => request<User>("/api/auth/me"),
  listCases: () => request<CaseItem[]>("/api/cases"),
  createCase: (payload: { title: string; description: string; fraud_category: string }) =>
    request<CaseItem>("/api/cases", { method: "POST", body: JSON.stringify(payload) }),
  requestApproval: (
    caseId: string,
    payload: {
      objective: string;
      scope_summary: string;
      approved_account_ids: string[];
      approved_target_identifiers: string[];
    }
  ) =>
    request<Approval>(`/api/cases/${caseId}/approvals`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  decideApproval: (
    caseId: string,
    approvalId: string,
    payload: { decision: "approved" | "rejected" | "revoked"; decision_notes: string }
  ) =>
    request<Approval>(`/api/cases/${caseId}/approvals/${approvalId}/decide`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listPendingApprovals: () => request<Approval[]>("/api/cases/approvals/pending"),
  getControlStatus: () => request<{ global_kill_switch: boolean }>("/api/controls/status"),
  toggleKillSwitch: (active: boolean, reason: string) =>
    request<{ global_kill_switch: boolean }>("/api/controls/kill-switch", {
      method: "POST",
      body: JSON.stringify({ active, reason }),
    }),
  setCaseMode: (caseId: string, mode: "auto" | "paused" | "human_takeover" | "killed", reason: string) =>
    request<{ case_id: string; status: string; control_mode: string }>(
      `/api/controls/cases/${caseId}/mode`,
      { method: "POST", body: JSON.stringify({ mode, reason }) }
    ),
  listConnectors: () => request<ConnectorInfo[]>("/api/connectors"),
  listAuditLogs: (limit = 100) => request<AuditEntry[]>(`/api/audit?limit=${limit}`),
  verifyAuditChain: () => request<AuditVerifyResult>("/api/audit/verify"),
  listConversations: () => request<any[]>("/api/conversations"),
  getConversationDetail: (id: string) => request<any>(`/api/conversations/${id}`),
  sendHumanMessage: (id: string, text: string) =>
    request<{ queue_id: string; status: string; error_reason: string | null }>(
      `/api/conversations/${id}/send`,
      { method: "POST", body: JSON.stringify({ text }) }
    ),
  listIndicators: () => request<any[]>("/api/correlations/indicators"),
  listMatches: () => request<any[]>("/api/correlations/matches"),
  listLinkCandidates: () => request<any[]>("/api/correlations/links"),
  runCorrelationScan: () =>
    request<{
      new_matches: number;
      new_link_candidates: number;
      exact_matches: number;
      fuzzy_matches: number;
    }>("/api/correlations/scan", { method: "POST" }),
  decideAccountLink: (linkId: string, decision: "approved" | "rejected", review_notes: string) =>
    request<{ id: string; status: string }>(`/api/correlations/links/${linkId}/decide`, {
      method: "POST",
      body: JSON.stringify({ decision, review_notes }),
    }),
  listProfiles: () => request<any[]>("/api/profiles"),
  generateProfile: (caseId: string) =>
    request<any>(`/api/profiles/${caseId}/generate`, { method: "POST" }),
  listExports: () => request<any[]>("/api/exports"),
};
