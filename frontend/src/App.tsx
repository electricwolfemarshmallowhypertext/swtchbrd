import {useCallback, useEffect, useRef, useState} from 'react';
import {useConversation} from '@elevenlabs/react';
import {Activity, ArrowRight, AudioLines, BookOpen, CalendarDays, ChartNoAxesColumnIncreasing, Check, ChevronDown, CircleAlert, CreditCard, Download, FileText, Headphones, Layers, Menu, MessageCircle, Plus, ShieldCheck, Sparkles, UserRound, X, Zap} from 'lucide-react';
import {Dialog} from './components/Dialog';
import {LiveSignal, SignalStages} from './components/LiveSignal';
import {Knowledge, Observability} from './components/Observability';
import {Workflow} from './components/Workflow';
import {deriveSignal, money, timeLabel, toolRuns} from './liveSignal';
import type {Account, Health, Message, Refund, Snapshot, Trace} from './types';

async function api(path: string, body?: unknown) {
  const response = await fetch('/api' + path, {method: body === undefined ? 'GET' : 'POST', headers: {'Content-Type': 'application/json', 'X-Swtchbrd': '1'}, body: body === undefined ? undefined : JSON.stringify(body)});
  if (!response.ok) {const data = await response.json().catch(() => ({})); throw new Error(typeof data.detail === 'string' ? data.detail : `Request failed (${response.status})`);}
  return response.json();
}
type Panel = 'sessions' | 'knowledge' | 'tools' | 'account' | 'receipt' | null;
const panelTitles = {sessions: 'Sessions', knowledge: 'Knowledge', tools: 'Tools', account: 'Demo account', receipt: 'Refund details'};
function BrandMark() {return <span className="brand-mark" aria-hidden="true"><i/><i/></span>;}

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [accounts, setAccounts] = useState<Record<string, Account>>({});
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [scenario, setScenario] = useState('maya');
  const [text, setText] = useState('');
  const [draft, setDraft] = useState('');
  const [optimistic, setOptimistic] = useState('');
  const [activeMessage, setActiveMessage] = useState('');
  const [activeTrace, setActiveTrace] = useState('');
  const [busy, setBusy] = useState(false);
  const [starting, setStarting] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [cancelled, setCancelled] = useState(false);
  const [error, setError] = useState('');
  const [traces, setTraces] = useState<Trace[]>([]);
  const [inspect, setInspect] = useState(false);
  const [voiceText, setVoiceText] = useState('');
  const [accessCode, setAccessCode] = useState('');
  const [ready, setReady] = useState(false);
  const [connection, setConnection] = useState<'online' | 'connecting' | 'offline'>('connecting');
  const [panel, setPanel] = useState<Panel>(null);
  const [navOpen, setNavOpen] = useState(false);
  const [composing, setComposing] = useState(true);
  const [drawerLayout, setDrawerLayout] = useState(() => matchMedia('(max-width: 1250px)').matches);
  const [receipt, setReceipt] = useState<Refund | null>(null);
  const demoStarting = useRef(false);
  const abort = useRef<AbortController | null>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const scroll = useRef<HTMLDivElement>(null);
  const voiceTimeout = useRef<ReturnType<typeof setTimeout> | null>(null);
  const voiceCap = useRef(0);
  const sid = snapshot?.session.id;
  const account = accounts[snapshot?.session.scenario ?? scenario];
  const refresh = useCallback(async (id: string) => {const result = await api('/sessions/' + id); setSnapshot(previous => previous?.session.id === id ? result : previous);}, []);
  const conversation = useConversation({
    onConnect: () => {setConnecting(false); setComposing(false); if (voiceCap.current) voiceTimeout.current = setTimeout(() => conversation.endSession(), voiceCap.current * 1000);},
    onMessage: message => setVoiceText(message.message),
    onError: message => {setError(String(message)); setConnecting(false);},
    onDisconnect: () => {setVoiceText(''); setConnecting(false); setComposing(true); if (voiceTimeout.current) clearTimeout(voiceTimeout.current); if (sid) void refresh(sid).catch(() => setConnection('offline'));},
  });
  const voiceActive = conversation.status === 'connected';
  const voiceConnecting = connecting || conversation.status === 'connecting';

  useEffect(() => {
    let live = true;
    Promise.all([api('/health'), api('/scenarios')]).then(async ([h, a]) => {
      if (!live) return;
      setHealth(h); setAccounts(a); setConnection('online');
      const saved = localStorage.getItem('swtchbrd_session');
      if (saved) {try {const restored = await api('/sessions/' + saved); if (live) {setSnapshot(restored); setScenario(restored.session.scenario); setComposing(restored.messages.length === 0);}} catch {localStorage.removeItem('swtchbrd_session');}}
      if (live) setReady(true);
    }).catch(e => {if (live) {setError(e.message); setConnection('offline');}});
    return () => {live = false;};
  }, []);
  useEffect(() => {
    const media = matchMedia('(max-width: 1250px)');
    const update = () => {setDrawerLayout(media.matches); if (media.matches) setInspect(false);};
    if (media.matches) setInspect(false);
    media.addEventListener('change', update);
    return () => media.removeEventListener('change', update);
  }, []);
  useEffect(() => {
    if (!sid) return;
    setTraces([]); setConnection('connecting');
    const events = new EventSource(`/api/sessions/${sid}/events`);
    events.onopen = () => setConnection('online');
    events.onerror = () => setConnection('offline');
    events.onmessage = event => {
      const item: Trace = JSON.parse(event.data);
      setTraces(previous => previous.some(e => e.id === item.id) ? previous : [...previous, item]);
      if (item.kind === 'turn.started') setCancelled(false);
      if (['turn.started', 'turn.finished', 'voice.connected', 'voice.disconnected'].includes(item.kind) || item.data.result?.refunded || item.data.result?.ticket_id) void refresh(sid).catch(() => setConnection('offline'));
    };
    return () => events.close();
  }, [sid, refresh]);
  useEffect(() => {if (scroll.current && (snapshot?.messages.length || draft || voiceText)) scroll.current.scrollTo({top: scroll.current.scrollHeight, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth'});}, [snapshot?.messages.length, snapshot?.refunds.length, draft, voiceText]);
  useEffect(() => () => {abort.current?.abort(); if (voiceTimeout.current) clearTimeout(voiceTimeout.current);}, []);

  async function newSession(selected = scenario) {
    setStarting(true); setError('');
    try {
      conversation.endSession(); abort.current?.abort();
      const result = await api('/sessions', {scenario: selected, access_code: accessCode});
      setSnapshot(result); setScenario(selected); setDraft(''); setOptimistic(''); setVoiceText(''); setActiveMessage(''); setCancelled(false); setText(''); setPanel(null); setComposing(true);
      localStorage.setItem('swtchbrd_session', result.session.id);
      return result as Snapshot;
    } catch (e) {setError((e as Error).message);} finally {setStarting(false);}
  }
  async function send(value: string, sessionId = sid) {
    if (!sessionId || busy || voiceActive || voiceConnecting || !value.trim()) return;
    const id = sessionId;
    setBusy(true); setError(''); setCancelled(false); setText(''); setDraft(''); setOptimistic(value); setActiveMessage(''); setActiveTrace(''); setComposing(false);
    const controller = new AbortController(); abort.current = controller;
    try {
      const response = await fetch(`/api/sessions/${id}/chat`, {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Swtchbrd': '1'}, body: JSON.stringify({text: value, request_id: crypto.randomUUID()}), signal: controller.signal});
      if (!response.ok || !response.body) throw new Error('Unable to start chat. Please retry.');
      const reader = response.body.getReader(); const decoder = new TextDecoder(); let pending = '';
      while (true) {
        const {done, value: chunk} = await reader.read(); if (done) break;
        pending += decoder.decode(chunk, {stream: true});
        const lines = pending.split('\n'); pending = lines.pop() ?? '';
        for (const line of lines) {if (!line) continue; const event = JSON.parse(line); if (event.kind === 'start') {setActiveMessage(event.data.message_id); setActiveTrace(event.data.trace);} if (event.kind === 'delta') setDraft(previous => previous + event.data.text); if (event.kind === 'error') setError(event.data.message);}
      }
    } catch (e) {if ((e as Error).name !== 'AbortError') setError((e as Error).message);}
    finally {await refresh(id).catch(() => setConnection('offline')); setBusy(false); setDraft(''); setOptimistic(''); setActiveMessage('');}
  }
  async function startRefundDemo() {
    if (demoStarting.current || busy || starting) return;
    demoStarting.current = true;
    try {
      const sessionId = sid && snapshot?.session.scenario === 'maya' ? sid : (await newSession('maya'))?.session.id;
      if (sessionId) await send('I was charged twice this month. Can I get a refund?', sessionId);
    } finally {demoStarting.current = false;}
  }
  async function startManualChat() {
    if (!sid && !await newSession()) return;
    focusChat();
  }
  async function toggleVoice() {
    if (voiceActive) {conversation.endSession(); return;}
    if (!sid || busy || voiceConnecting) return;
    setConnecting(true); setError(''); setCancelled(false);
    try {
      const permission = await navigator.mediaDevices.getUserMedia({audio: true}); permission.getTracks().forEach(track => track.stop());
      const data = await api(`/sessions/${sid}/voice/token`, {}); voiceCap.current = data.max_seconds;
      await conversation.startSession({conversationToken: data.token, connectionType: 'webrtc', dynamicVariables: {secret__swtchbrd_grant: data.grant}});
    } catch (e) {setError((e as Error).message); setConnecting(false); conversation.endSession();}
  }
  function focusChat() {if (voiceActive) conversation.endSession(); setComposing(true); setNavOpen(false); requestAnimationFrame(() => input.current?.focus());}
  function stopResponse() {setCancelled(true); abort.current?.abort();}
  async function armFault(fault: string) {if (!sid) return; try {await api(`/sessions/${sid}/fault`, {fault}); await refresh(sid);} catch (e) {setError((e as Error).message);}}
  function openPanel(next: Panel) {setNavOpen(false); setPanel(next);}
  function showReceipt(item: Refund) {setReceipt(item); setPanel('receipt');}
  function downloadReceipt(item: Refund) {
    const blob = new Blob([JSON.stringify({simulated: true, status: 'completed', amount: money(item.amount_cents), refund_id: item.receipt, transaction_id: item.transaction_id, completed_at: new Date(item.created * 1000).toISOString(), payment_method: null}, null, 2)], {type: 'application/json'});
    const url = URL.createObjectURL(blob); const a = document.createElement('a'); a.href = url; a.download = `${item.receipt}.json`; a.click(); URL.revokeObjectURL(url);
  }
  const runs = toolRuns(traces);
  const signal = deriveSignal({snapshot, events: traces, busy, activeTrace: busy ? activeTrace : undefined, typing: Boolean(text.trim()), voiceActive, speaking: conversation.isSpeaking, connecting: voiceConnecting, cancelled, error});
  const blocked = busy || starting || voiceActive || voiceConnecting;
  const actualMessages = snapshot?.messages ?? [];
  const activePersisted = Boolean(activeMessage && actualMessages.some(m => m.id === activeMessage));
  const visibleMessages: Message[] = actualMessages.map(m => m.id === activeMessage && busy ? {...m, text: draft, status: 'streaming'} : m);
  if (busy && !activePersisted) visibleMessages.push({id: 'sending-user', role: 'user', text: optimistic, channel: 'chat', status: 'sending', created: 0}, {id: 'streaming-assistant', role: 'assistant', text: draft, channel: 'chat', status: 'streaming', created: 0});
  const users = visibleMessages.filter(m => m.role === 'user');
  const navItems = [{label: 'Support', icon: MessageCircle, panel: null}, {label: 'Sessions', icon: CalendarDays, panel: 'sessions'}, {label: 'Knowledge', icon: BookOpen, panel: 'knowledge'}, {label: 'Tools', icon: Layers, panel: 'tools'}, {label: 'Observability', icon: ChartNoAxesColumnIncreasing, panel: 'observability'}] as const;
  const navigation = <>
    <a className="brand" href="/" aria-label="swtchbrd home"><span><BrandMark/><strong>swtchbrd</strong></span><small>AI Support Agent</small></a>
    <nav aria-label="Main navigation">{navItems.map(({label, icon: Icon, panel: target}) => <button key={label} className={`nav-item ${panel === target || target === null && !panel ? 'selected' : ''}`} aria-current={target === null && !panel ? 'page' : undefined} onClick={() => {if (target === 'observability') {setInspect(true); setNavOpen(false);} else if (target) openPanel(target); else {setPanel(null); focusChat();}}}><Icon size={23}/><span>{label}</span></button>)}</nav>
    <div className="nav-divider"/>
    <svg className="sidebar-waves" viewBox="0 0 250 270" preserveAspectRatio="none" aria-hidden="true"><path fill="#fce9fb" d="M0 120 C80 190 118 39 250 52 V270 H0Z"/><path fill="#f0d8ff" d="M0 168 C81 227 157 99 250 98 V270 H0Z"/><path fill="#e3b6ff" d="M0 196 C97 234 142 107 250 148 C140 164 110 270 0 265Z"/></svg>
    <div className={`system-status ${connection}`}><span/>{connection === 'online' ? 'System Online' : connection === 'connecting' ? 'Connecting' : 'Connection interrupted'}</div>
  </>;

  return <div className={`app-shell ${inspect && !drawerLayout ? 'with-inspector' : ''}`}>
    <aside className="sidebar">{navigation}</aside>
    <main className="main">
      <header className="app-header"><button className="icon-button mobile-menu" aria-label="Open navigation" onClick={() => setNavOpen(true)}><Menu size={24}/></button><div className="heading-copy"><h1>Voice. Chat. <span>Action.</span></h1><p>Support, from question to resolution.</p></div>
        <div className="header-controls">{health?.voice_configured ? <div className={`voice-session ${voiceActive ? 'connected' : ''}`}><span className="voice-session-icon"><AudioLines size={23}/></span><strong>Voice Session</strong><span className={`connection-label ${voiceActive ? 'live' : ''}`}><i/>{voiceActive ? 'Live' : voiceConnecting ? 'Connecting' : health?.voice_configured ? 'Idle' : 'Idle'}</span></div> : <span className="channel-label"><MessageCircle size={16}/> Chat</span>}<span className="header-divider"/><span className="session-id" title={sid}>Session: <strong>{sid ? sid.slice(0, 8) : 'Not started'}</strong></span><button className="profile-button" aria-label="Open account" title={account?.name ?? 'Demo account'} onClick={() => openPanel('account')}><span><UserRound size={26}/></span><ChevronDown size={18}/></button>{!inspect && <button className="icon-button open-observability" aria-label="Open observability" onClick={() => setInspect(true)}><Activity size={24}/></button>}</div>
      </header>
      <div className="workspace"><section className={`conversation-workspace ${actualMessages.length || busy ? 'has-conversation' : ''}`} aria-label="Support conversation">
        <p className="signal-explainer">Request progress</p>
        <SignalStages signal={signal}/>
        {error && <div className="error-banner" role="alert"><CircleAlert size={19}/><span>{error}</span><button className="text-button" onClick={focusChat}>Return to chat</button><button className="icon-button" aria-label="Dismiss error" onClick={() => setError('')}><X size={17}/></button></div>}
        <div className="conversation-scroll" ref={scroll}>
          {!users.length && <section className="welcome"><div className="welcome-mark"><BrandMark/></div><h2>Try swtchbrd.</h2><p>Explore a duplicate charge, check the refund policy, and approve a simulated refund. Every step stays in one conversation.</p><div className="demo-scenario"><strong>Maya Chen’s demo account</strong><span>Pro subscriber · Duplicate billing issue · Simulated account</span></div><div className="start-demo">{!sid && health?.access_code_required && <input aria-label="Demo access code" type="password" placeholder="Demo access code" value={accessCode} onChange={event => setAccessCode(event.target.value)}/>}<button className="primary next-action" disabled={!ready || starting || busy} onClick={() => void startRefundDemo()}>{starting ? 'Starting…' : 'Try the refund demo'}<ArrowRight size={17}/></button><button className="text-button manual-chat" disabled={!ready || starting || busy} onClick={() => void startManualChat()}>Ask your own question</button></div><p className="demo-note"><ShieldCheck size={14}/> No real payments. You approve any simulated refund.</p><p className="inspect-hint"><button className="text-button" onClick={() => setInspect(true)}>Inspect the workflow</button> to see the steps and policy checks behind each answer.</p>{sid && <div className="suggestions"><button onClick={() => void send('What is your policy on cryptocurrency payments?')}>Ask an unknown policy question <ArrowRight size={15}/></button></div>}</section>}
          {sid && users.length > 0 && !snapshot?.session.verified && !busy && !snapshot?.tickets.length && account && <aside className="verification-guide" aria-label="Demo verification"><strong>Demo verification</strong><span>Next: verify the sample account to check eligibility. Use {account.email} · PIN {account.pin}.</span><button className="text-button next-action" disabled={blocked} onClick={() => void send(`${account.email} ${account.pin}`)}>Send demo verification</button></aside>}
          <div className="message-list" role="log" aria-label="Conversation" aria-live="off">{users.map((user, index) => {
            const nextUser = users[index + 1]; const startIndex = visibleMessages.findIndex(m => m.id === user.id); const endIndex = nextUser ? visibleMessages.findIndex(m => m.id === nextUser.id) : visibleMessages.length;
            const replies = visibleMessages.slice(startIndex + 1, endIndex).filter(m => m.role === 'assistant');
            const nextCreated = nextUser?.created || (nextUser?.id === 'sending-user' ? traces.find(event => event.kind === 'turn.started' && event.trace === activeTrace)?.created : undefined);
            const turnRuns = user.id === 'sending-user' ? runs.filter(run => run.trace === activeTrace) : user.created ? runs.filter(run => run.started >= user.created && (nextCreated ? run.started < nextCreated : !nextUser)) : [];
            return <div className="conversation-turn" key={user.id}><MessageRow message={user} customer={account?.name}/><div className="inline-workflow"><Workflow runs={turnRuns}/></div>{replies.map(message => <MessageRow key={message.id} message={message}/>)}</div>;
          })}</div>
          {voiceActive && voiceText && <div className="voice-transcript"><AudioLines size={16}/><span>Live transcript: {voiceText}</span></div>}
          {snapshot?.session.pending && !busy && <div className="outcome-alignment"><section className="approval-card"><ShieldCheck size={23}/><div><h3>Awaiting your approval</h3><p>The eligibility check passed. Confirm to authorize the simulated refund.</p></div><button className="primary next-action" disabled={voiceActive} onClick={() => void send('confirm refund')}>Confirm refund <Check size={16}/></button></section></div>}
          {snapshot?.refunds.map(item => <div className="outcome-alignment" key={item.receipt}><section className="refund-card receipt" aria-label="Confirmed simulated refund"><header><span className="refund-check"><Check size={24}/></span><h2>Refund executed</h2><button className="receipt-button" onClick={() => downloadReceipt(item)}><FileText size={16}/>Refund receipt<Download size={15}/></button></header><dl><div><dt>Amount</dt><dd className="refund-amount">{money(item.amount_cents)}</dd></div><div><dt>Method</dt><dd className="unavailable" title="Payment details are not included in this demo">Not provided</dd></div><div><dt>Refund ID</dt><dd className="refund-id">{item.receipt}</dd></div><div><dt>Status</dt><dd><span className="completed-badge">Completed</span></dd></div></dl><small>Simulated refund · {timeLabel(item.created)}</small></section><div className="follow-ups"><button className="next-action" onClick={() => showReceipt(item)}><FileText size={17}/>View refund details</button><button onClick={() => openPanel('account')}><CreditCard size={18}/>Check my billing</button><button onClick={focusChat}><Sparkles size={18}/>Anything else I can help with?</button></div></div>)}
          {snapshot?.tickets.map(ticket => <section key={ticket.id} className="ticket outcome-alignment"><Headphones size={24}/><div><h3>Escalated to human review</h3><p>{ticket.reason}</p><span>{ticket.id} · {timeLabel(ticket.created)} · Simulated ticket</span></div></section>)}
          {signal.kind === 'denied' && <div className="policy-denied outcome-alignment"><ShieldCheck size={22}/><div><h3>Refund not eligible</h3><p>The policy check denied this action. No refund was executed.</p></div></div>}
          {signal.kind === 'cancelled' && <div className="cancelled-note outcome-alignment"><X size={18}/>Response cancelled. Existing receipts and account state are preserved.<button className="text-button" onClick={focusChat}>Continue in chat</button></div>}
        </div>
        {sid && <LiveSignal signal={signal} voiceActive={voiceActive} speaking={conversation.isSpeaking} connecting={voiceConnecting} voiceAvailable={Boolean(health?.voice_configured)} canStart={Boolean(sid) && !starting} busy={busy} composing={composing} text={text} setText={setText} onSend={() => void send(text)} onVoice={() => void toggleVoice()} onKeyboard={focusChat} onMore={() => openPanel('tools')} onStop={stopResponse} getVolume={() => conversation.isSpeaking ? conversation.getOutputVolume() : conversation.getInputVolume()} inputRef={input}/>}
        <div className="workspace-foot"><span>{health?.mode === 'live' ? 'AI-assisted support' : 'Guided demo · Scripted responses'}</span><span>Sample accounts · No real payments</span></div>
      </section>{inspect && !drawerLayout && <aside className="inspector" aria-label="Observability"><Observability snapshot={snapshot} events={traces} signal={signal} onClose={() => setInspect(false)}/></aside>}</div>
    </main>
    <Dialog title="Navigation" open={navOpen} onClose={() => setNavOpen(false)} className="navigation-dialog"><div className="mobile-navigation">{navigation}</div></Dialog>
    <Dialog title="Observability" open={inspect && drawerLayout} onClose={() => setInspect(false)} className="observability-dialog">{drawerLayout && <Observability snapshot={snapshot} events={traces} signal={signal} onClose={() => setInspect(false)}/>}</Dialog>
    <Dialog title={panel ? panelTitles[panel] : 'Conversation details'} open={Boolean(panel)} onClose={() => setPanel(null)}>
      {panel === 'sessions' && <div className="session-panel">
        <p className="panel-intro">A session is one support conversation. Your current conversation is saved in this browser so you can return to it.</p>
        <section className="session-summary"><span className="eyebrow">Current conversation</span><h3>{sid ? `Support for ${account?.name ?? 'your demo account'}` : 'No conversation started yet'}</h3><p>{sid ? `${snapshot?.messages.length ?? 0} messages · ${signal.label}` : 'Start with the refund demo, or ask a question of your own.'}</p>
          {sid && <button className="primary" onClick={() => {setPanel(null); focusChat();}}>Continue conversation <ArrowRight size={17}/></button>}
        </section>
        <section className="session-options"><h3>Try another scenario</h3><p>Choose a sample customer from the account menu to explore a different billing situation. Starting again opens a separate conversation.</p><button className="text-button" onClick={() => setPanel('account')}>Choose a demo account <ArrowRight size={16}/></button></section>
        {sid && <details className="technical-details"><summary>Session reference</summary><dl className="details-list"><div><dt>ID</dt><dd>{sid}</dd></div><div><dt>Started</dt><dd>{snapshot ? new Date(snapshot.session.created * 1000).toLocaleString() : 'Not started'}</dd></div></dl></details>}
        {!sid && <button className="primary" disabled={!ready || blocked} onClick={() => {setPanel(null); void startRefundDemo();}}>Try the refund demo <ArrowRight size={17}/></button>}
      </div>}
      {panel === 'account' && <div className="account-panel">
        <label htmlFor="scenario">Choose a customer</label><select id="scenario" value={scenario} disabled={blocked} onChange={event => {setScenario(event.target.value); if (sid) void newSession(event.target.value);}}>{Object.entries(accounts).map(([id, a]) => <option key={id} value={id}>{a.name}</option>)}</select>
        {account && <><p className="mock-label">Synthetic demo account · No real payment data</p><h3>{account.name}</h3><dl className="details-list"><div><dt>Email</dt><dd>{account.email}</dd></div><div><dt>Demo PIN</dt><dd>{account.pin}</dd></div><div><dt>Subscription</dt><dd>{account.tier} · {account.contract.replaceAll('_', ' ')}</dd></div><div><dt>Disputed charge</dt><dd>{money(account.amount_cents)} · {account.age_days} days ago</dd></div><div><dt>Payment method</dt><dd>Not available</dd></div></dl></>}
        {health?.access_code_required && <input aria-label="Demo access code" type="password" placeholder="Demo access code" value={accessCode} onChange={event => setAccessCode(event.target.value)}/>}
        <button className="primary" disabled={blocked || !ready} onClick={() => void newSession()}><Plus size={17}/>{sid ? 'New session' : 'Start a conversation'}</button><p className="metric-note">Changing the demo customer starts a new isolated session. Chat and voice use the same session.</p>
      </div>}
      {panel === 'knowledge' && <Knowledge snapshot={snapshot} events={traces}/>}
      {panel === 'tools' && <div className="tools-panel"><Workflow runs={runs}/>{!runs.length && <p className="empty-copy">Completed and ongoing support steps will appear here.</p>}<section className="recovery-controls"><h3><Zap size={18}/> Recovery controls</h3><p>Test how this demo recovers when a support step fails.</p><button disabled={!sid || blocked} onClick={() => void armFault('retrieval')}>Fail next policy lookup</button><button disabled={!sid || blocked} onClick={() => void armFault('refund_after_commit')}>Lose next refund acknowledgement</button>{snapshot?.session.fault && <p role="status">Armed: {snapshot.session.fault.replaceAll('_', ' ')}</p>}</section></div>}
      {panel === 'receipt' && receipt && <div className="receipt-details"><span className="completed-badge">Completed · Simulated</span><h3>{money(receipt.amount_cents)} refund</h3><dl className="details-list"><div><dt>Reference</dt><dd>{receipt.receipt}</dd></div><div><dt>Transaction</dt><dd>{receipt.transaction_id}</dd></div><div><dt>Completed</dt><dd>{new Date(receipt.created * 1000).toLocaleString()}</dd></div><div><dt>Payment method</dt><dd>Not available</dd></div></dl><button className="primary" onClick={() => downloadReceipt(receipt)}><Download size={17}/>Download receipt</button></div>}
    </Dialog>
  </div>;
}

function MessageRow({message, customer}: {message: Message; customer?: string}) {
  return <article className={`message ${message.role}`} aria-label={`${message.role === 'user' ? customer ?? 'Customer' : 'swtchbrd'} message`}><span className="message-avatar">{message.role === 'user' ? <UserRound size={24}/> : <BrandMark/>}</span><div className="message-content"><div className="message-bubble">{message.text || (message.status === 'streaming' ? 'Processing your request…' : 'Response interrupted.')}</div>{message.status === 'interrupted' && <small>Interrupted · Generated text may not have been heard</small>}{message.status === 'error' && <small>Response failed · Recorded actions are preserved</small>}</div><time className="message-time" dateTime={message.created ? new Date(message.created * 1000).toISOString() : undefined}>{message.created ? timeLabel(message.created) : message.role === 'user' ? 'Sending' : 'Streaming'}{message.channel === 'voice' && <AudioLines size={12} aria-label="Voice"/>}</time></article>;
}
