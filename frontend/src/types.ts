export type Account = {name: string; email: string; pin: string; tier: string; contract: string; amount_cents: number; age_days: number; duplicate: boolean};
export type Message = {id: string; role: string; text: string; channel: string; status: string; created: number};
export type Refund = {receipt: string; transaction_id: string; amount_cents: number; created: number};
export type Ticket = {id: string; reason: string; created: number; details: Record<string, unknown>};
export type Evidence = {id: string; title: string; text: string; score: number; document_id?: string; chunk_id?: string; heading?: string; version?: string; synthetic?: boolean; source_path?: string; source_url?: string; content_hash?: string; start_line?: number; end_line?: number};
export type ToolResult = {
  [key: string]: unknown;
  error?: string; verified?: boolean; customer?: string; tier?: string; contract?: string;
  evidence?: Evidence[] | string; sufficient?: boolean; score?: number; threshold?: number;
  eligible?: boolean; confirmation_required?: boolean; policy_id?: string; reason?: string;
  refunded?: boolean; already_refunded?: boolean; duplicate_prevented?: boolean;
  receipt?: string; amount_cents?: number; ticket_id?: string; escalation?: {ticket_id: string};
};
export type Trace = {id: number; kind: string; trace: string; created: number; data: {
  [key: string]: unknown;
  tool?: string; result?: ToolResult; latency_ms?: number; status?: string; message?: string;
  input_tokens?: number; output_tokens?: number; estimated_cost_usd?: number;
}};
export type Snapshot = {
  session: {id: string; scenario: string; state: string; verified: number; pending: string | null; evidence: string | null; fault: string | null; created: number};
  messages: Message[]; refunds: Refund[]; tickets: Ticket[];
  spend: {provider: string; reserved: number; actual: number | null}[];
};
export type Health = {mode: string; provider?: string; voice_configured: boolean; rag: string; model: string | null; access_code_required: boolean};
export type SignalKind = 'ready' | 'listening' | 'thinking' | 'acting' | 'resolved' | 'awaiting' | 'escalated' | 'failed' | 'cancelled' | 'denied' | 'connecting' | 'speaking';
export type Signal = {kind: SignalKind; label: string; description: string};
export type ToolRun = {id: number; trace: string; name: string; started: number; ended?: number; duration?: number; status: 'running' | 'completed' | 'failed' | 'cancelled'; result?: ToolResult};
