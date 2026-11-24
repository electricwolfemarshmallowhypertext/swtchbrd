import { useCallback, useEffect, useRef, useState } from 'react';
import { useConversation } from '@elevenlabs/react';
import { Activity, ArrowDown, ArrowRight, Check, ChevronDown, CircleHelp, Headphones, MessageSquare, Mic, Plus, Radio, Send, ShieldCheck, Square, X, Zap } from 'lucide-react';

type Account = {name: string; email: string; pin: string; tier: string; contract: string; amount_cents: number; age_days: number; duplicate: boolean};
type Message = {id: string; role: string; text: string; channel: string; status: string};
type Snapshot = {session: {id: string; scenario: string; state: string; verified: number; pending: string | null; fault: string | null}; messages: Message[]; refunds: {receipt: string; amount_cents: number}[]; tickets: {id: string; reason: string}[]; spend: {provider: string; reserved: number; actual: number | null}[]};
type Trace = {id: number; kind: string; trace: string; created: number; data: Record<string, unknown>};
type Health = {mode: string; voice_configured: boolean; rag: string; model: string; access_code_required: boolean};

async function api(path: string, body?: unknown) {
  const response = await fetch('/api' + path, {method: body === undefined ? 'GET' : 'POST', headers: {'Content-Type': 'application/json', 'X-Swtchbrd': '1'}, body: body === undefined ? undefined : JSON.stringify(body)});
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(typeof data.detail === 'string' ? data.detail : `Request failed (${response.status})`);
  }
  return response.json();
}

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [accounts, setAccounts] = useState<Record<string, Account>>({});
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [scenario, setScenario] = useState('maya');
  const [text, setText] = useState('');
  const [draft, setDraft] = useState('');
  const [optimistic, setOptimistic] = useState('');
  const [busy, setBusy] = useState(false);
  const [starting, setStarting] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [error, setError] = useState('');
  const [traces, setTraces] = useState<Trace[]>([]);
  const [inspect, setInspect] = useState(true);
  const [voiceText, setVoiceText] = useState('');
  const [accessCode, setAccessCode] = useState('');
  const [ready, setReady] = useState(false);
  const abort = useRef<AbortController | null>(null);
  const bottom = useRef<HTMLDivElement>(null);
  const voiceTimeout = useRef<ReturnType<typeof setTimeout> | null>(null);
  const sid = snapshot?.session.id;
  const account = accounts[snapshot?.session.scenario ?? scenario];

  const refresh = useCallback(async (id: string) => {
    const result = await api('/sessions/' + id);
    setSnapshot(previous => previous?.session.id === id ? result : previous);
  }, []);

  const conversation = useConversation({
    onMessage: message => setVoiceText(message.message),
    onError: message => setError(String(message)),
    onDisconnect: () => { setVoiceText(''); setConnecting(false); if (voiceTimeout.current) clearTimeout(voiceTimeout.current); if (sid) void refresh(sid); },
  });
  const voiceActive = conversation.status === 'connected';

  useEffect(() => {
    let live = true;
    Promise.all([api('/health'), api('/scenarios')]).then(async ([h, a]) => {
      if (!live) return;
      setHealth(h); setAccounts(a);
      const saved = localStorage.getItem('swtchbrd_session');
      if (saved) {
        try { const restored = await api('/sessions/' + saved); if (live) { setSnapshot(restored); setScenario(restored.session.scenario); } }
        catch { localStorage.removeItem('swtchbrd_session'); }
      }
      if (live) setReady(true);
    }).catch(e => { if (live) setError(e.message); });
    return () => { live = false; };
  }, []);

  useEffect(() => {
    if (!sid) return;
    setTraces([]);
    const events = new EventSource(`/api/sessions/${sid}/events`);
    events.onmessage = event => {
      const item: Trace = JSON.parse(event.data);
      setTraces(previous => previous.some(e => e.id === item.id) ? previous : [...previous, item]);
      if (['turn.finished', 'voice.connected', 'voice.disconnected'].includes(item.kind)) void refresh(sid);
    };
    return () => events.close();
  }, [sid, refresh]);
  useEffect(() => { bottom.current?.scrollIntoView({behavior: 'smooth'}); }, [snapshot?.messages.length, draft, voiceText]);
  useEffect(() => () => { abort.current?.abort(); if (voiceTimeout.current) clearTimeout(voiceTimeout.current); }, []);

  async function newSession(selected = scenario) {
    setStarting(true); setError('');
    try {
      await conversation.endSession();
      abort.current?.abort();
      const result = await api('/sessions', {scenario: selected, access_code: accessCode});
      setSnapshot(result); setScenario(selected); setDraft(''); setOptimistic(''); setVoiceText('');
      localStorage.setItem('swtchbrd_session', result.session.id);
    } catch (e) { setError((e as Error).message); }
    finally { setStarting(false); }
  }

  async function send(value: string) {
    if (!sid || busy || voiceActive || connecting || !value.trim()) return;
    const id = sid;
    setBusy(true); setError(''); setText(''); setDraft(''); setOptimistic(value);
    const controller = new AbortController(); abort.current = controller;
    try {
      const response = await fetch(`/api/sessions/${id}/chat`, {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Swtchbrd': '1'}, body: JSON.stringify({text: value, request_id: crypto.randomUUID()}), signal: controller.signal});
      if (!response.ok || !response.body) throw new Error('Unable to start chat. Please retry.');
      const reader = response.body.getReader(); const decoder = new TextDecoder(); let pending = '';
      while (true) {
        const {done, value: chunk} = await reader.read();
        if (done) break;
        pending += decoder.decode(chunk, {stream: true});
        const lines = pending.split('\n'); pending = lines.pop() ?? '';
        for (const line of lines) {
          if (!line) continue;
          const event = JSON.parse(line);
          if (event.kind === 'delta') setDraft(previous => previous + event.data.text);
          if (event.kind === 'error') setError(event.data.message);
        }
      }
    } catch (e) { if ((e as Error).name !== 'AbortError') setError((e as Error).message); }
    finally { await refresh(id).catch(() => undefined); setBusy(false); setDraft(''); setOptimistic(''); }
  }

  async function toggleVoice() {
    if (voiceActive) { await conversation.endSession(); return; }
    if (!sid || busy || connecting) return;
    setConnecting(true); setError('');
    try {
      const permission = await navigator.mediaDevices.getUserMedia({audio: true});
      permission.getTracks().forEach(track => track.stop());
      const data = await api(`/sessions/${sid}/voice/token`, {});
      await conversation.startSession({conversationToken: data.token, connectionType: 'webrtc', dynamicVariables: {secret__swtchbrd_grant: data.grant}});
      voiceTimeout.current = setTimeout(() => void conversation.endSession(), data.max_seconds * 1000);
    } catch (e) { setError((e as Error).message); await conversation.endSession(); }
    finally { setConnecting(false); }
  }

  async function armFault(fault: string) {
    if (!sid) return;
    try { await api(`/sessions/${sid}/fault`, {fault}); await refresh(sid); }
    catch (e) { setError((e as Error).message); }
  }

  const toolCount = traces.filter(t => t.kind === 'tool.completed' || t.kind === 'tool.failed').length;
  const usage = traces.filter(t => t.kind === 'llm.usage');
  const tokens = usage.reduce((sum, t) => sum + Number(t.data.input_tokens) + Number(t.data.output_tokens), 0);
  const cost = snapshot?.spend.reduce((sum, row) => sum + (row.actual ?? row.reserved), 0) ?? 0;
  const latestEvidence = [...traces].reverse().find(t => t.kind === 'tool.completed' && t.data.tool === 'retrieve_policy');
  const evidence = latestEvidence?.data.result as {evidence?: {id: string; title: string; text: string; score: number}[]; sufficient: boolean} | undefined;
  const blocked = busy || starting || voiceActive || connecting;

  return <div className="app-shell">
    <aside className="sidebar">
      <a className="brand" href="/" aria-label="swtchbrd home"><span className="brand-mark"><Radio size={23}/></span>swtchbrd<span className="brand-dot">.</span></a>
      <div className="workspace-label">THE SUPPORT WORKSPACE</div>
      <button className="nav-item selected"><MessageSquare size={17}/> Conversations <span className="nav-count">01</span></button>
      <button className="nav-item" onClick={() => setInspect(!inspect)}><Activity size={17}/> Activity & traces</button>
      <div className="sidebar-divider"/>
      <div className="sidebar-section-title">DEMO ACCOUNT <span>SIMULATED</span></div>
      <label className="scenario-label" htmlFor="scenario">Choose a customer</label>
      <div className="select-wrap"><select id="scenario" value={scenario} disabled={blocked} onChange={e => {setScenario(e.target.value); if (sid) void newSession(e.target.value);}}>{Object.entries(accounts).map(([id, a]) => <option key={id} value={id}>{a.name}</option>)}</select><ChevronDown size={15}/></div>
      {account && <div className="account-card"><div className="avatar">{account.name.split(' ').map(n => n[0]).join('')}</div><h3>{account.name}</h3><p>{account.tier} plan <span>·</span> {account.contract === 'monthly' ? 'Monthly' : 'Annual contract'}</p><div className="account-line"><span>Email</span><strong>{account.email}</strong></div><div className="account-line"><span>Demo PIN</span><strong>{account.pin}</strong></div><div className="account-line"><span>Disputed charge</span><strong>${(account.amount_cents/100).toFixed(2)}</strong></div><div className="account-line"><span>Charged</span><strong>{account.age_days} days ago</strong></div><div className="account-tag">{account.duplicate ? 'Duplicate charge' : account.contract === 'annual_locked' ? 'Contract review' : 'Outside refund window'}</div></div>}
      <div className="sidebar-bottom"><div className="system-dot"/> One session. Every channel.<p>Identity, history, and actions stay together.</p><div className="sidebar-version">swtchbrd / assessment build <span>v0.1</span></div></div>
    </aside>

    <main className="main">
      <header className="topbar"><div className="breadcrumbs">Workspace <span>/</span> <strong>Billing support</strong></div><div className="topbar-actions"><span className="mode-badge"><span/>{health?.mode === 'live' ? 'Claude connected' : 'Fixture mode · no LLM spend'}</span><button className="icon-button" aria-label="Toggle activity panel" onClick={() => setInspect(!inspect)}><Activity size={19}/></button></div></header>
      <section className="page-heading"><div><div className="eyebrow">VOICE. CHAT. ACTION.</div><h1>One continuous conversation<span>.</span></h1><p>Start with a message. Switch to voice. Pick up exactly where you left off.</p></div><button className="secondary new-session" disabled={blocked || !ready} onClick={() => void newSession()}><Plus size={16}/> New session</button></section>
      {error && <div className="error-banner" role="alert"><CircleHelp size={17}/><span>{error}</span><button aria-label="Dismiss error" onClick={() => setError('')}><X size={16}/></button></div>}
      {account && <div className="mobile-credentials">Demo login: <strong>{account.email}</strong> <span>PIN {account.pin}</span></div>}
      <div className={'work-grid ' + (!inspect ? 'without-inspector' : '')}>
        <section className="conversation-panel">
          <div className="conversation-heading"><div className="agent-icon"><Radio size={21}/></div><div><h2>Billing assistant</h2><p><span className="status-dot"/>{voiceActive ? 'Voice connected' : 'Ready to help'} <span className="subtle">/ shared session</span></p></div><span className="session-chip">{sid ? sid.slice(0, 8) : 'NEW SESSION'}</span></div>
          <div className="message-list" role="log" aria-label="Conversation">
            {!snapshot?.messages.length && !busy && <div className="welcome"><div className="welcome-symbol"><Radio size={30}/></div><div className="eyebrow">A LITTLE LESS BACK AND FORTH</div><h2>Let's get it sorted.</h2><p>I can check a charge, explain the refund policy,<br className="desktop-break"/> and help you take the next step.</p>{!sid ? <div className="start-demo">{health?.access_code_required && <input aria-label="Demo access code" type="password" placeholder="Demo access code" value={accessCode} onChange={e => setAccessCode(e.target.value)}/>}<button className="primary" disabled={!ready || starting} onClick={() => void newSession()}>{starting ? 'Starting…' : 'Start a conversation'}<ArrowRight size={17}/></button></div> : <div className="suggestions"><button onClick={() => void send('I was charged twice. Can I get a refund?')}>I was charged twice <ArrowRight size={14}/></button><button onClick={() => void send('What is your policy on cryptocurrency payments?')}>Ask an unknown policy question <ArrowRight size={14}/></button></div>}<div className="simulation-note"><ShieldCheck size={14}/> Demo accounts. Simulated actions. Real policy checks.</div></div>}
            {snapshot?.messages.filter(m => m.status !== 'streaming').map(message => <div key={message.id} className={'message ' + message.role}><div className="message-label">{message.role === 'user' ? account?.name.split(' ')[0] : 'swtchbrd'}<span>{message.channel === 'voice' ? <Mic size={12}/> : <MessageSquare size={12}/>} {message.channel}</span></div><div className="message-bubble">{message.text || 'Response interrupted.'}</div>{message.status !== 'complete' && <small>{message.status} · committed actions are preserved</small>}</div>)}
            {busy && <><div className="message user"><div className="message-label">You <span>chat</span></div><div className="message-bubble">{optimistic}</div></div><div className="message assistant"><div className="message-label">swtchbrd <span className="typing">working</span></div><div className="message-bubble">{draft || <span className="thinking">Checking the details<span>…</span></span>}</div></div></>}
            {snapshot?.session.pending && !busy && <div className="action-card"><ShieldCheck size={20}/><div><strong>Ready for your confirmation</strong><p>The policy check passed. Authorize the simulated refund.</p></div><button className="primary" disabled={voiceActive} onClick={() => void send('confirm refund')}>Confirm refund <Check size={14}/></button></div>}
            {snapshot?.refunds.map(r => <div key={r.receipt} className="receipt"><Check size={18}/><div><strong>Simulated refund confirmed · ${(r.amount_cents/100).toFixed(2)}</strong><p>{r.receipt}</p></div></div>)}
            {snapshot?.tickets.map(t => <div key={t.id} className="ticket"><Headphones size={18}/><div><strong>Human review · {t.id}</strong><p>{t.reason}</p></div></div>)}
            <div ref={bottom}/>
          </div>
          {voiceActive && <div className="voice-strip"><div className={'waveform ' + (conversation.isSpeaking ? 'speaking' : '')}>{Array.from({length: 18}, (_, i) => <i key={i} style={{animationDelay: `${i*0.08}s`}}/>)}</div><strong>{conversation.isSpeaking ? 'Speaking — you can interrupt' : 'Listening…'}</strong><p>{voiceText || 'Your chat history and pending actions are already here.'}</p></div>}
          <div className="composer-wrap"><form className="composer" onSubmit={e => {e.preventDefault(); void send(text);}}><textarea aria-label="Message" placeholder={voiceActive ? 'Voice is active. End the call to type.' : 'Ask about your subscription or a charge…'} value={text} disabled={!sid || blocked} onChange={e => setText(e.target.value)} onKeyDown={e => {if (e.key === 'Enter' && !e.shiftKey) {e.preventDefault(); void send(text);}}} rows={2} maxLength={2000}/><div className="composer-bottom"><button type="button" className={'voice-button ' + (voiceActive ? 'active' : '')} onClick={() => void toggleVoice()} disabled={!sid || busy || connecting || !health?.voice_configured} title={!health?.voice_configured ? 'Configure ElevenLabs to enable real voice' : 'Switch to ElevenLabs voice'}>{voiceActive ? <Square size={14}/> : <Mic size={16}/>} {connecting ? 'Connecting…' : voiceActive ? 'End voice' : 'Switch to voice'}</button>{busy ? <button type="button" className="send-button" aria-label="Stop response" onClick={() => abort.current?.abort()}><Square size={15}/></button> : <button className="send-button" aria-label="Send message" disabled={!sid || blocked || !text.trim()}><Send size={17}/></button>}</div></form><p className="composer-note"><ShieldCheck size={12}/> {health?.voice_configured ? 'Voice powered by ElevenLabs. All account actions are simulated.' : 'ElevenLabs voice awaits configuration. All account actions are simulated.'}</p></div>
        </section>

        {inspect && <aside className="inspector"><div className="inspector-heading"><span><Activity size={16}/> Under the hood</span><span className="live-label"><span/> LIVE</span></div><div className="state-block"><div className="eyebrow">CONVERSATION STATE</div><strong>{(snapshot?.session.state ?? 'NEW').replaceAll('_', ' ').toLowerCase()}</strong><div className="state-steps">{['Identity', 'Policy', 'Action'].map((label, i) => <div key={label} className={(i === 0 && snapshot?.session.verified || i === 1 && evidence?.sufficient || i === 2 && snapshot?.refunds.length) ? 'done' : ''}><span>{i === 0 && snapshot?.session.verified || i === 1 && evidence?.sufficient || i === 2 && snapshot?.refunds.length ? <Check size={10}/> : i + 1}</span>{label}</div>)}</div></div><div className="metrics"><div><strong>{toolCount.toString().padStart(2, '0')}</strong><span>Tool calls</span></div><div><strong>{tokens.toLocaleString()}</strong><span>LLM tokens</span></div><div><strong>${cost.toFixed(3)}</strong><span>Est. + reserved</span></div></div><div className="trace-title">ACTIVITY TIMELINE <span>{traces.length}</span></div><div className="timeline">{!traces.length && <div className="timeline-empty"><Zap size={21}/><p>Every decision leaves a trail.</p><span>Tool calls, evidence, timing, and usage appear here as you talk.</span></div>}{traces.map(event => <details className={'trace ' + (event.kind.includes('failed') || event.kind.includes('interrupted') ? 'warning' : '')} key={event.id}><summary><span className="trace-dot"/><div><strong>{String(event.data.tool ?? event.kind).replaceAll('_', ' ')}</strong><span>{event.kind}{event.data.latency_ms !== undefined ? ` · ${event.data.latency_ms} ms` : ''}</span></div><ChevronDown size={12}/></summary><code>trace {event.trace.slice(0, 12)}</code><pre>{JSON.stringify(event.data, null, 2)}</pre></details>)}</div>{evidence?.evidence?.length ? <div className="evidence"><div className="eyebrow">POLICY EVIDENCE</div>{evidence.evidence.map(p => <details key={p.id}><summary>{p.title}<span>{p.score.toFixed(3)}</span></summary><p>{p.text}</p><code>{p.id}</code></details>)}<small>Cosine similarity · not a confidence probability</small></div> : null}<details className="demo-controls"><summary><Zap size={14}/> Recovery controls <ChevronDown size={13}/></summary><p>Inject a one-time failure into this session.</p><button disabled={!sid || blocked} onClick={() => void armFault('retrieval')}>Fail next policy lookup</button><button disabled={!sid || blocked} onClick={() => void armFault('refund_after_commit')}>Lose next refund acknowledgement</button>{snapshot?.session.fault && <small>Armed: {snapshot.session.fault.replaceAll('_', ' ')}</small>}</details><div className="inspector-foot"><ArrowDown size={12}/> Persistent events · shared across chat & voice</div></aside>}
      </div><footer className="page-footer"><span>Built for the handoff between conversation and action.</span><span><span className="status-dot"/>{health?.rag ?? 'Connecting'} <span className="footer-separator">/</span> SQLite state</span></footer>
    </main>
  </div>;
}
