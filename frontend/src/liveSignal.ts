import type {Signal, Snapshot, ToolRun, Trace, ToolResult} from './types';

export const money = (cents: number) => new Intl.NumberFormat('en-US', {style: 'currency', currency: 'USD'}).format(cents / 100);
export const timeLabel = (timestamp?: number, seconds = false) => timestamp ? new Date(timestamp * 1000).toLocaleTimeString([], {hour: 'numeric', minute: '2-digit', ...(seconds ? {second: '2-digit'} : {})}) : 'In progress';
export const durationLabel = (ms?: number) => ms === undefined ? 'Not recorded' : ms < 1000 ? `${Math.round(ms)} ms` : `${(ms / 1000).toFixed(2)} s`;

export function toolRuns(events: Trace[]): ToolRun[] {
  const runs: ToolRun[] = [];
  for (const event of events) {
    if (event.kind === 'tool.started') runs.push({id: event.id, trace: event.trace, name: event.data.tool ?? 'Tool', started: event.created, status: 'running'});
    if (event.kind === 'tool.completed' || event.kind === 'tool.failed') {
      const row = [...runs].reverse().find(run => run.trace === event.trace && run.name === event.data.tool && run.status === 'running');
      if (row) Object.assign(row, {ended: event.created, duration: event.data.latency_ms, result: event.data.result, status: event.kind === 'tool.failed' ? 'failed' : 'completed'});
    }
    if (event.kind === 'turn.interrupted' || event.kind === 'turn.failed' || event.kind === 'turn.finished') {
      runs.filter(run => run.trace === event.trace && run.status === 'running').forEach(run => { run.status = event.kind === 'turn.interrupted' || event.data.status === 'interrupted' ? 'cancelled' : 'failed'; });
    }
  }
  return runs;
}

export function resultSummary(name: string, result?: ToolResult): string {
  if (!result) return 'Waiting for the backend result';
  if (result.error) return result.error;
  if (name === 'verify_identity') return result.verified ? `${result.customer} verified · ${result.tier} · ${String(result.contract).replaceAll('_', ' ')}` : 'Identity was not verified';
  if (name === 'retrieve_policy') return `Policy evidence ${result.sufficient ? 'retrieved' : 'below threshold'}${result.score !== undefined ? ` · Similarity ${result.score.toFixed(3)}` : ''}`;
  if (name === 'check_eligibility') return result.already_refunded ? `Already refunded · ${result.receipt}` : result.eligible ? `Eligible under ${result.policy_id} · Customer approval required` : result.reason ?? 'Not eligible';
  if (name === 'execute_refund' && result.refunded) return `${money(result.amount_cents ?? 0)} simulated refund · ${result.receipt}${result.duplicate_prevented ? ' · Existing receipt recovered' : ''}`;
  if (name === 'create_escalation') return `Human review · ${result.ticket_id}`;
  if (name === 'cancel_refund') return result.cancelled ? 'Pending refund proposal cancelled' : String(result.reason ?? 'No pending refund proposal');
  return 'Result received';
}

export function deriveSignal(input: {snapshot: Snapshot | null; events: Trace[]; busy: boolean; activeTrace?: string; typing: boolean; voiceActive: boolean; speaking: boolean; connecting: boolean; cancelled: boolean; error: string}): Signal {
  const {snapshot, events, busy, typing, voiceActive, speaking, connecting, cancelled, error} = input;
  const start = [...events].reverse().find(event => event.kind === 'turn.started' && (input.activeTrace === undefined || event.trace === input.activeTrace));
  const current = start ? events.filter(event => event.trace === start.trace) : [];
  const finish = current.find(event => event.kind === 'turn.finished');
  const running = toolRuns(current).find(run => run.status === 'running');
  const lastTool = [...current].reverse().find(event => event.kind.startsWith('tool.') && event.kind !== 'tool.started');
  const refund = [...snapshot?.refunds ?? []].sort((a, b) => b.created - a.created)[0];
  const confirmed = [...current].reverse().find(event => event.kind === 'tool.completed' && (event.data.result?.refunded || event.data.result?.already_refunded));
  const recentRefund = refund && (start ? refund.created >= start.created : !busy);
  const working = busy || Boolean(start && !finish);
  if (typing) return {kind: 'listening', label: 'Listening', description: 'Your next message · Same conversation'};
  if (connecting) return {kind: 'connecting', label: 'Connecting', description: 'Opening your ElevenLabs voice session'};
  if (cancelled || current.some(event => event.kind === 'turn.interrupted') || finish?.data.status === 'interrupted') return {kind: 'cancelled', label: 'Cancelled', description: 'Response stopped · Recorded actions are preserved'};
  if (error || current.some(event => event.kind === 'turn.failed') || finish?.data.status === 'error') return {kind: 'failed', label: 'Failed', description: error || 'Request failed · Review the trace or retry'};
  if (running) return {kind: 'acting', label: 'Acting', description: `${running.name} · Tools execute`};
  const escalation = [...current].reverse().find(event => event.data.result?.ticket_id || event.data.result?.escalation?.ticket_id);
  if (escalation || (!working && snapshot?.session.state === 'ESCALATED')) {
    const ticket = escalation?.data.result?.ticket_id ?? escalation?.data.result?.escalation?.ticket_id ?? snapshot?.tickets.at(-1)?.id;
    return {kind: 'escalated', label: 'Escalated', description: `Human assistance required${ticket ? ` · ${ticket}` : ''}`};
  }
  if (lastTool?.kind === 'tool.failed') return {kind: 'failed', label: 'Failed', description: working ? 'Tool failed · Recovery is being evaluated' : 'Tool failed · Review the result and retry'};
  if (confirmed || recentRefund) return {kind: 'resolved', label: 'Resolved', description: `Refund completed · ${money(confirmed?.data.result?.amount_cents ?? refund?.amount_cents ?? 0)}`};
  if (working) return {kind: 'thinking', label: 'Thinking', description: 'Processing your request · Agent decides'};
  if (snapshot?.session.state === 'CANCELLED') return {kind: 'cancelled', label: 'Cancelled', description: 'Refund proposal withdrawn · No pending approval'};
  if (snapshot?.session.state === 'DENIED') return {kind: 'denied', label: 'Not eligible', description: 'Policy limits prevent this refund · No action completed'};
  if (snapshot?.session.pending) return {kind: 'awaiting', label: 'Awaiting approval', description: 'Confirm the proposed refund to continue'};
  if (voiceActive) return {kind: speaking ? 'speaking' : 'listening', label: speaking ? 'Speaking' : 'Listening', description: speaking ? 'Agent speaking · You can interrupt' : 'Microphone connected · Customer speaks'};
  return {kind: 'ready', label: 'Ready to listen', description: snapshot ? 'Type a message or switch to voice' : 'Start a conversation to begin'};
}
