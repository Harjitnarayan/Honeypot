import {
  AlertTriangle,
  Bot,
  MessageSquare,
  Send,
  ShieldAlert,
  ShieldCheck,
  User as UserIcon,
} from "lucide-react";
import { type FormEvent, useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import { MonoText, PillCard } from "../components/PillCard";
import { StatusBadge } from "../components/StatusBadge";

interface ConversationSummary {
  id: string;
  case_id: string;
  platform: string;
  external_thread_id: string;
  target_identifier: string;
  control_mode: string;
  status: string;
  last_message_at: string | null;
}

interface EvidenceMsg {
  id: string;
  direction: string;
  sender_role: string;
  sender_external_id: string;
  body_text: string;
  message_sha256: string;
  received_or_sent_at: string;
}

interface QueueItem {
  id: string;
  source: string;
  draft_text: string;
  status: string;
  error_reason: string | null;
  policy_gate: {
    decision: string;
    triggered_rules: string[];
    explanation: string;
    checked_at: string;
  } | null;
  created_at: string;
}

interface ConversationDetail {
  conversation: ConversationSummary;
  messages: EvidenceMsg[];
  agent_runs: Array<{
    id: string;
    llm_provider: string;
    llm_model: string;
    confidence: number | null;
    escalated: boolean;
    escalation_reason: string | null;
    latency_ms: number;
  }>;
  outbound_queue: QueueItem[];
}

export function ConversationsPage() {
  const [list, setList] = useState<ConversationSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<ConversationDetail | null>(null);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadList = useCallback(async () => {
    try {
      const rows = await api.listConversations();
      setList(rows);
      if (!selectedId && rows.length > 0) setSelectedId(rows[0].id);
    } catch {
      // backend may be offline
    }
  }, [selectedId]);

  const loadDetail = useCallback(async (id: string) => {
    try {
      const d = await api.getConversationDetail(id);
      setDetail(d);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load conversation");
    }
  }, []);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  useEffect(() => {
    if (selectedId) void loadDetail(selectedId);
  }, [selectedId, loadDetail]);

  async function handleSend(e: FormEvent) {
    e.preventDefault();
    if (!selectedId || !draft.trim()) return;
    setError("");
    setNotice("");
    try {
      const res = await api.sendHumanMessage(selectedId, draft.trim());
      if (res.status === "policy_blocked") {
        setError(`Blocked by Policy Gate: ${res.error_reason || "Policy violation"}`);
      } else if (res.status === "sent") {
        setNotice("Message passed Policy Gate and was sent via connector.");
        setDraft("");
      } else {
        setNotice(`Queue status: ${res.status} (${res.error_reason || ""})`);
      }
      await loadDetail(selectedId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send message");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Conversations & Policy Gate</h1>
        <p className="text-sm text-ink/70 mt-1">
          Append-only evidence timeline separated from AI runs and deterministic Policy Gate logs.
        </p>
      </div>

      {error && (
        <div className="rounded-2xl bg-danger text-white px-4 py-3 text-sm font-semibold flex items-center gap-2">
          <ShieldAlert className="h-4 w-4 shrink-0" />
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-2xl bg-lime text-ink px-4 py-3 text-sm font-semibold">
          {notice}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <PillCard className="lg:col-span-1 space-y-3">
          <h2 className="text-lg font-bold flex items-center gap-2">
            <MessageSquare className="h-5 w-5 text-royal" />
            Active Threads
          </h2>
          {list.length === 0 ? (
            <p className="text-sm text-ink/60 py-6 text-center">
              No live conversations yet. Connect Telegram in <MonoText>.env</MonoText> and message
              your test bot to begin.
            </p>
          ) : (
            list.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => setSelectedId(c.id)}
                className={`w-full text-left rounded-2xl border px-4 py-3 transition ${
                  selectedId === c.id
                    ? "border-royal bg-navy text-white"
                    : "border-ink/15 bg-white text-ink hover:border-royal"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-sm truncate">{c.target_identifier}</span>
                  <StatusBadge status={c.status} />
                </div>
                <MonoText className={selectedId === c.id ? "text-white/75" : "text-ink/60"}>
                  {c.platform} · thread {c.external_thread_id}
                </MonoText>
              </button>
            ))
          )}
        </PillCard>

        <div className="lg:col-span-2 space-y-6">
          {!detail ? (
            <PillCard>
              <p className="text-sm text-ink/60 py-10 text-center">
                Select a conversation to inspect append-only messages and Policy Gate checks.
              </p>
            </PillCard>
          ) : (
            <>
              <PillCard className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-lg font-bold">{detail.conversation.target_identifier}</h2>
                    <MonoText className="text-ink/60">
                      {detail.conversation.platform} · {detail.conversation.id}
                    </MonoText>
                  </div>
                  <div className="flex gap-2">
                    <StatusBadge status={detail.conversation.control_mode} />
                    <StatusBadge status={detail.conversation.status} />
                  </div>
                </div>

                <div className="space-y-3 max-h-[380px] overflow-y-auto pr-1">
                  {detail.messages.map((m) => {
                    const isOut = m.direction === "outbound";
                    return (
                      <div
                        key={m.id}
                        className={`rounded-2xl border px-4 py-3 ${
                          isOut
                            ? "bg-navy text-white border-navy ml-8"
                            : "bg-white text-ink border-ink/15 mr-8"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2 mb-1">
                          <span className="inline-flex items-center gap-1.5 text-xs font-semibold">
                            {m.sender_role === "agent" ? (
                              <Bot className="h-3.5 w-3.5" />
                            ) : (
                              <UserIcon className="h-3.5 w-3.5" />
                            )}
                            {m.sender_role}
                          </span>
                          <MonoText className={isOut ? "text-white/70" : "text-ink/55"}>
                            sha256:{m.message_sha256.slice(0, 12)}
                          </MonoText>
                        </div>
                        <p className="text-sm whitespace-pre-wrap">{m.body_text}</p>
                      </div>
                    );
                  })}
                </div>

                <form onSubmit={handleSend} className="flex gap-2 pt-3 border-t border-ink/10">
                  <input
                    value={draft}
                    onChange={(e) => setDraft(e.target.value)}
                    placeholder="Human takeover reply (still checked by Policy Gate)..."
                    className="flex-1 rounded-full border border-ink/25 px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-royal"
                  />
                  <button
                    type="submit"
                    className="inline-flex items-center gap-1.5 rounded-full bg-royal text-white px-5 py-2.5 text-sm font-semibold hover:opacity-90"
                  >
                    <Send className="h-4 w-4" />
                    Send
                  </button>
                </form>
              </PillCard>

              <PillCard className="space-y-3">
                <h3 className="text-base font-bold flex items-center gap-2">
                  <ShieldCheck className="h-4 w-4 text-royal" />
                  Outbound Queue & Policy Gate Log
                </h3>
                {detail.outbound_queue.length === 0 ? (
                  <p className="text-xs text-ink/60">No outbound drafts yet.</p>
                ) : (
                  detail.outbound_queue.map((q) => (
                    <div
                      key={q.id}
                      className="rounded-2xl border border-ink/15 px-4 py-3 space-y-1.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <MonoText className="text-ink/60">
                          source={q.source} · {new Date(q.created_at).toISOString()}
                        </MonoText>
                        <StatusBadge
                          status={
                            q.status === "policy_blocked" || q.status === "cancelled_by_control"
                              ? "rejected"
                              : q.status === "sent"
                                ? "approved"
                                : "pending"
                          }
                        />
                      </div>
                      <p className="text-sm">{q.draft_text}</p>
                      {q.policy_gate && (
                        <div className="text-xs flex items-start gap-2 pt-1 text-ink/75">
                          {q.policy_gate.decision === "block" ? (
                            <AlertTriangle className="h-3.5 w-3.5 text-danger shrink-0 mt-0.5" />
                          ) : (
                            <ShieldCheck className="h-3.5 w-3.5 text-royal shrink-0 mt-0.5" />
                          )}
                          <span>
                            <strong>{q.policy_gate.decision.toUpperCase()}</strong>
                            {q.policy_gate.triggered_rules.length > 0 &&
                              ` [${q.policy_gate.triggered_rules.join(", ")}]`}
                            : {q.policy_gate.explanation}
                          </span>
                        </div>
                      )}
                    </div>
                  ))
                )}
              </PillCard>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
