export type UserRole = "admin" | "investigator" | "analyst" | "auditor";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface Approval {
  id: string;
  case_id: string;
  objective: string;
  scope_summary: string;
  approved_account_ids: string[];
  approved_target_identifiers: string[];
  status: "pending" | "approved" | "rejected" | "revoked";
  requested_by: string;
  decided_by: string | null;
  decision_notes: string | null;
  decided_at: string | null;
  created_at: string;
}

export interface CaseItem {
  id: string;
  case_number: string;
  title: string;
  description: string;
  fraud_category: string;
  status: "draft" | "pending_approval" | "active" | "paused" | "closed" | "killed";
  control_mode: "auto" | "paused" | "human_takeover" | "killed";
  created_by: string;
  created_at: string;
  updated_at: string;
  approvals: Approval[];
}

export interface ConnectorInfo {
  platform: string;
  display_name: string;
  status: "live" | "restricted" | "pending_approval" | "error" | "disconnected";
  status_reason: string;
  is_simulator: boolean;
  is_configured: boolean;
  restrictions: string[];
  phase: number;
}

export interface AuditEntry {
  id: number;
  timestamp: string;
  actor_id: string | null;
  actor_role: string;
  action: string;
  entity_type: string;
  entity_id: string;
  payload_json: Record<string, unknown>;
  prev_hash: string;
  entry_hash: string;
}

export interface AuditVerifyResult {
  valid: boolean;
  total_entries: number;
  broken_at_id: number | null;
  reason: string | null;
}

export interface WsEvent {
  type: string;
  data: Record<string, unknown>;
}
