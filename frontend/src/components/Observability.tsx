import {useEffect, useRef, useState} from 'react';
import {Activity, AudioLines, Check, CircleAlert, Clock3, FileText, Headphones, LoaderCircle, ShieldCheck, X} from 'lucide-react';
import {durationLabel, money, timeLabel, toolRuns} from '../liveSignal';
import type {Signal, Snapshot, ToolResult, Trace} from '../types';

export const getEvidence = (snapshot: Snapshot | null, events: Trace[]): ToolResult | undefined => {
  const result = [...events].reverse().find(event => event.data.tool === 'retrieve_policy' && event.data.result)?.data.result;
  if (result) return result;
  try {return snapshot?.session.evidence ? JSON.parse(snapshot.session.evidence) : undefined;} catch {return undefined;}
};

export function Knowledge({snapshot, events}: {snapshot: Snapshot | null; events: Trace[]}) {
  const evidence = getEvidence(snapshot, events);
  return <div className="evidence"><p className="panel-intro">These are the policy passages found for this conversation. Read them to understand which rules support the answer. All documents are sample policies for this demo.</p>
    {Array.isArray(evidence?.evidence) && evidence.evidence.length ? evidence.evidence.map(policy => <details className="policy-passage" key={policy.chunk_id ?? policy.id}><summary><span>{policy.title}</span><span>Read policy</span></summary>
      {policy.heading && <h3 className="source-heading">{policy.heading}</h3>}<p className="policy-text">{policy.text}</p>
      {policy.source_url?.startsWith('/api/knowledge/') && <a className="policy-source-link" href={policy.source_url} target="_blank" rel="noreferrer">Open full sample document ↗</a>}
      <details className="technical-details"><summary>Source and retrieval details</summary><p className="metric-note">Similarity: {policy.score.toFixed(3)}. This measures how closely the passage matches the query, not whether the answer is correct.</p>{policy.synthetic && <p className="source-label">Synthetic support document · Version {policy.version}</p>}<code>{policy.id}</code>{policy.chunk_id && <div className="source-reference"><code>Chunk: {policy.chunk_id}</code><span>{policy.source_path} · Lines {policy.start_line}–{policy.end_line}</span><small>Source SHA-256: {policy.content_hash}</small></div>}</details>
    </details>) : <section className="session-summary"><h3>No policies consulted yet</h3><p>Start the refund demo or ask a billing-policy question in Support. The passages used to answer it will appear here after the policy lookup.</p></section>}
  </div>;
}

export function Observability({snapshot, events, signal, onClose}: {snapshot: Snapshot | null; events: Trace[]; signal: Signal; onClose: () => void}) {
  const tabs = ['Trace', 'Metrics', 'Usage', 'Cost'] as const;
  const [tab, setTab] = useState<typeof tabs[number]>('Trace');
  const tabButtons = useRef<(HTMLButtonElement | null)[]>([]);
  const traceScroll = useRef<HTMLOListElement>(null);
  const runs = toolRuns(events);
  const evidence = getEvidence(snapshot, events);
  const lastResult = (name: string) => [...events].reverse().find(event => event.kind === 'tool.completed' && event.data.tool === name)?.data.result;
  const identity = lastResult('verify_identity');
  const eligibility = lastResult('check_eligibility');
  const usages = events.filter(event => event.kind === 'llm.usage');
  const prompts = events.filter(event => event.kind === 'llm.request');
  const finished = events.filter(event => event.kind === 'turn.finished');
  const inputTokens = usages.reduce((sum, event) => sum + (event.data.input_tokens ?? 0), 0);
  const outputTokens = usages.reduce((sum, event) => sum + (event.data.output_tokens ?? 0), 0);
  const costs = snapshot?.spend ?? [];
  const estimated = costs.reduce((sum, row) => sum + (row.actual ?? 0), 0);
  const reserved = costs.reduce((sum, row) => sum + (row.actual === null ? row.reserved : 0), 0);
  const summary: string[] = [];
  if (snapshot?.session.verified) summary.push(`Verified ${identity?.customer ?? 'customer identity'}${identity?.tier ? ` (${identity.tier}, ${String(identity.contract).replaceAll('_', ' ')})` : ''}.`);
  if (evidence?.score !== undefined) summary.push(`${evidence.sufficient ? 'Retrieved applicable policy evidence' : 'Withheld an answer below the retrieval threshold'} (similarity ${evidence.score.toFixed(3)}).`);
  snapshot?.refunds.forEach(refund => summary.push(`Executed a simulated ${money(refund.amount_cents)} refund (${refund.receipt}).`));
  if (snapshot?.session.state === 'DENIED') summary.push('Automatic refund denied by policy.');
  snapshot?.tickets.forEach(ticket => summary.push(`Created human-review ticket ${ticket.id}.`));
  const traceItems = [
    ...(snapshot?.messages ?? []).filter(message => message.status !== 'streaming').map(message => {
      const turn = [...events].reverse().find(event => event.kind === 'turn.started' && event.created <= message.created);
      const end = message.role === 'assistant' && turn ? events.find(event => event.kind === 'turn.finished' && event.trace === turn.trace) : undefined;
      return {id: `message-${message.id}`, label: message.role === 'user' ? 'User message' : 'Agent response', time: end?.created ?? message.created, state: message.status === 'complete' ? 'completed' : message.status === 'interrupted' ? 'cancelled' : 'failed', detail: {channel: message.channel, status: message.status, created_at: timeLabel(message.created, true), completed_at: end ? timeLabel(end.created, true) : null}};
    }),
    ...runs.map(run => ({id: `tool-${run.id}`, label: run.name, time: run.ended ?? run.started, state: run.status, detail: {trace: run.trace, started_at: timeLabel(run.started, true), completed_at: run.ended ? timeLabel(run.ended, true) : null, latency_ms: run.duration, result: run.result}})),
    ...events.filter(event => event.kind === 'turn.started' || event.kind === 'turn.interrupted' || event.kind === 'turn.failed').map(event => ({id: `event-${event.id}`, label: event.kind === 'turn.started' ? 'Agent processing' : event.kind === 'turn.interrupted' ? 'Response cancelled' : 'Request failed', time: event.created, state: event.kind === 'turn.started' ? events.some(e => e.trace === event.trace && e.kind === 'turn.finished') ? 'completed' : 'running' : event.kind === 'turn.interrupted' ? 'cancelled' : 'failed', detail: {trace: event.trace, ...event.data}})),
    ...(snapshot?.refunds ?? []).map(refund => ({id: `refund-${refund.receipt}`, label: 'Refund confirmed', time: refund.created, state: 'completed', detail: {receipt: refund.receipt, amount: money(refund.amount_cents), simulated: true}})),
  ].sort((a, b) => a.time - b.time);
  useEffect(() => {if (traceScroll.current) traceScroll.current.scrollTop = traceScroll.current.scrollHeight;}, [traceItems.length, tab]);
  const pending = Boolean(snapshot?.session.pending);
  return <div className="observability-content">
    <header className="inspector-heading"><h2><AudioLines size={25}/> Observability</h2><button className="icon-button" onClick={onClose} aria-label="Close observability"><X size={22}/></button></header>
    <div className="inspector-tabs" role="tablist" aria-label="Observability views">{tabs.map((name, i) => <button key={name} ref={node => {tabButtons.current[i] = node;}} id={`tab-${name}`} role="tab" aria-selected={tab === name} aria-controls={`panel-${name}`} tabIndex={tab === name ? 0 : -1} onClick={() => setTab(name)} onKeyDown={event => {let next = i; if (event.key === 'ArrowRight') next = (i + 1) % 4; else if (event.key === 'ArrowLeft') next = (i + 3) % 4; else if (event.key === 'Home') next = 0; else if (event.key === 'End') next = 3; else return; event.preventDefault(); setTab(tabs[next]); tabButtons.current[next]?.focus();}}>{name}</button>)}</div>
    <div className="inspector-scroll" role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`} tabIndex={0}>
      {tab === 'Trace' && <>
        <section className="diagnostic-card execution-trace"><header><h3>Execution trace</h3><span className={`status-badge badge-${signal.kind}`}>{signal.kind === 'resolved' ? 'Completed' : signal.label}</span></header>
          {traceItems.length ? <ol ref={traceScroll} tabIndex={0} aria-label="Recorded execution events">{traceItems.map(item => <li key={item.id}><details><summary><span className={`event-state ${item.state}`}>{item.state === 'completed' ? <Check size={13}/> : item.state === 'failed' ? <CircleAlert size={13}/> : item.state === 'cancelled' ? <X size={13}/> : <LoaderCircle size={13}/>}</span><span>{item.label}</span><time dateTime={new Date(item.time * 1000).toISOString()}>{timeLabel(item.time, true)}</time></summary><pre>{JSON.stringify(item.detail, null, 2)}</pre></details></li>)}</ol> : <p className="empty-copy">Your conversation and verified tool events will appear here.</p>}
        </section>
        <section className="diagnostic-card prompt-traces"><h3><FileText size={20}/> Model prompts</h3>
          <p className="metric-note">Recorded provider requests with credentials redacted. Returned model output is unverified until backend validation; it is not a completed action.</p>
          {prompts.length ? prompts.map(event => {
            const returned = events.find(item => item.kind === 'llm.response' && item.data.request_id === event.data.request_id);
            return <details key={event.id}><summary>{String(event.data.provider)} · {String(event.data.phase).replaceAll('_', ' ')} · {timeLabel(event.created, true)}</summary><h4>Request</h4><pre>{JSON.stringify(event.data, null, 2)}</pre><h4>Returned model output · unverified</h4>{returned ? <pre>{JSON.stringify(returned.data, null, 2)}</pre> : <p>No model response recorded for this request.</p>}</details>;
          }) : <p className="empty-copy">No model requests recorded. Fixture mode does not call an LLM.</p>}
        </section>
        <section className="diagnostic-card"><h3><FileText size={20}/> Execution summary</h3><p className="execution-summary">{summary.join(' ') || 'No completed operations in this session.'}</p></section>
        <section className="diagnostic-card guardrails"><h3><ShieldCheck size={21}/> Guardrails</h3>
          <Guard status={evidence?.score === undefined ? 'unknown' : evidence.sufficient ? 'pass' : 'fail'} text={evidence?.score === undefined ? 'Retrieval not yet evaluated' : `Similarity: ${evidence.score.toFixed(3)} (threshold ${evidence.threshold?.toFixed(2) ?? 'not supplied'})`}/>
          <Guard status={eligibility?.eligible || eligibility?.already_refunded ? 'pass' : eligibility?.eligible === false ? 'fail' : 'unknown'} text={eligibility?.eligible ? 'Within refund policy scope' : eligibility?.already_refunded ? 'Existing refund verified' : eligibility?.eligible === false ? 'Outside automatic refund policy' : 'Policy eligibility not yet evaluated'}/>
          <Guard status={snapshot?.refunds.length ? 'pass' : 'unknown'} text={snapshot?.refunds.length ? 'Confirmed action recorded by backend' : pending ? 'Customer authorization required' : 'No refund action authorized'}/>
          <Guard status={snapshot?.tickets.length ? 'attention' : snapshot?.refunds.length ? 'pass' : 'unknown'} text={snapshot?.tickets.length ? `Human review: ${snapshot.tickets.at(-1)?.id}` : snapshot?.refunds.length ? 'No escalation recorded' : 'No escalation recorded yet'}/>
          <p className="metric-note">Similarity is not answer-correctness probability. Refund policy and amounts are enforced by the backend.</p>
        </section>
      </>}
      {tab === 'Metrics' && <>
        <section className="diagnostic-card"><h3><Clock3 size={20}/> Measured latency</h3><Metric label="Latest turn · end-to-end" value={durationLabel(finished.at(-1)?.data.latency_ms)}/><Metric label="Latest model response" value={durationLabel(usages.at(-1)?.data.latency_ms)}/><Metric label="Voice first-audio latency" value="Not recorded"/><p className="metric-note">Voice timing is not exposed by the current backend contract.</p></section>
        <section className="diagnostic-card"><h3><Activity size={20}/> Tool durations</h3>{runs.length ? runs.map(run => <Metric key={run.id} label={run.name} value={durationLabel(run.duration)}/>) : <p className="empty-copy">No tools have run.</p>}</section>
      </>}
      {tab === 'Usage' && <section className="diagnostic-card"><h3><Activity size={20}/> Recorded usage</h3><Metric label="Model input tokens" value={inputTokens.toLocaleString()}/><Metric label="Model output tokens" value={outputTokens.toLocaleString()}/><Metric label="Total tokens" value={(inputTokens + outputTokens).toLocaleString()}/><Metric label="Audio usage" value="Not reported"/><p className="metric-note">{usages.length ? 'Token counts come from provider usage events.' : 'No model usage events have been recorded.'} Actual voice usage must be checked in ElevenLabs.</p></section>}
      {tab === 'Cost' && <section className="diagnostic-card"><h3><FileText size={20}/> Estimated API cost</h3><Metric label="Usage-based estimate" value={`$${estimated.toFixed(4)}`}/><Metric label="Unsettled reservations" value={`$${reserved.toFixed(4)}`}/><Metric label="Estimate + reservations" value={`$${(estimated + reserved).toFixed(4)}`}/>{[...new Set(costs.map(row => row.provider))].map(provider => <Metric key={provider} label={provider} value={`$${costs.filter(row => row.provider === provider).reduce((sum, row) => sum + (row.actual ?? row.reserved), 0).toFixed(4)}`}/>)}{usages.some(event => event.data.provider === 'ollama') && <p className="metric-note">Local Ollama: no per-token API charge. Hardware and electricity costs are excluded.</p>}<p className="metric-note">Estimates use recorded usage and server-configured pricing. Reservations are conservative limits, not an invoice or a credit balance.</p></section>}
    </div>
  </div>;
}

function Metric({label, value}: {label: string; value: string}) {return <div className="metric-row"><span>{label}</span><strong>{value}</strong></div>;}
function Guard({status, text}: {status: 'pass' | 'fail' | 'unknown' | 'attention'; text: string}) {return <div className={`guard-row ${status}`}><span>{status === 'pass' ? <Check size={14}/> : status === 'fail' ? <X size={14}/> : status === 'attention' ? <Headphones size={14}/> : <Clock3 size={14}/>}</span><p>{text}</p></div>;}
