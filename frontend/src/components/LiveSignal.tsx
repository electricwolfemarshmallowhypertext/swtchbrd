import {useEffect, useId, useRef} from 'react';
import {AudioLines, Check, CircleAlert, Headphones, Keyboard, Layers, LoaderCircle, Mic, MicOff, MoreHorizontal, Send, ShieldCheck, Sparkles, Square, X} from 'lucide-react';
import type {Signal, SignalKind} from '../types';

const stages = [
  {kind: 'listening', title: 'Listening', description: 'Customer speaks', icon: AudioLines},
  {kind: 'thinking', title: 'Thinking', description: 'Agent decides', icon: Sparkles},
  {kind: 'acting', title: 'Acting', description: 'Tools execute', icon: Layers},
  {kind: 'resolved', title: 'Resolved', description: 'Action confirmed', icon: Check},
] as const;

export function SignalStages({signal}: {signal: Signal}) {
  return <section className={`signal-stages state-${signal.kind}`} aria-label="Live Signal stages">
    {stages.map(({kind, title, description, icon: Icon}, index) => <div className={`stage stage-${kind} ${signal.kind === kind ? 'current' : ''}`} key={kind} aria-current={signal.kind === kind ? 'step' : undefined}>
      <div className="stage-symbol"><Icon size={26}/></div><div className="stage-label"><span className="stage-number">0{index + 1}</span><strong>{title}</strong><small>{description}</small></div>{index < 3 && <span className="stage-connector" aria-hidden="true"/>}
    </div>)}
  </section>;
}

export function SignalIcon({kind, size = 27}: {kind: SignalKind; size?: number}) {
  const Icon = kind === 'resolved' ? Check : kind === 'acting' ? Layers : kind === 'thinking' ? Sparkles : kind === 'escalated' ? Headphones : kind === 'failed' || kind === 'denied' ? CircleAlert : kind === 'cancelled' ? X : kind === 'awaiting' ? ShieldCheck : kind === 'connecting' ? LoaderCircle : AudioLines;
  return <Icon size={size}/>;
}

function SignalWave({signal, audioActive, getVolume}: {signal: Signal; audioActive: boolean; getVolume: () => number}) {
  const wave = useRef<SVGSVGElement>(null);
  const sample = useRef(getVolume); sample.current = getVolume;
  const id = useId().replaceAll(':', '');
  useEffect(() => {
    if (!audioActive) {wave.current?.style.setProperty('--audio-level', '0'); return;}
    let frame = 0;
    const update = () => {
      const measured = sample.current();
      const level = Number.isFinite(measured) ? Math.min(1, Math.max(0, measured)) : 0;
      wave.current?.style.setProperty('--audio-level', String(level));
      frame = requestAnimationFrame(update);
    };
    update();
    return () => cancelAnimationFrame(frame);
  }, [audioActive]);
  return <svg ref={wave} className={`signal-wave ${audioActive ? 'measured-audio' : 'status-signal'}`} viewBox="0 0 440 90" aria-hidden="true" preserveAspectRatio="none">
    <defs><linearGradient id={id} x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stopColor="currentColor" stopOpacity=".6"/><stop offset="100%" stopColor="currentColor" stopOpacity=".04"/></linearGradient></defs>
    <g className={`wave-shapes wave-${signal.kind}`} fill={`url(#${id})`}>
      <path d="M0 45 C30 33 48 51 70 37 S110 5 145 30 S195 71 230 43 S280 2 315 26 S385 60 440 45 C385 68 350 53 310 47 S268 28 230 53 S178 80 140 54 S72 62 0 45Z"/>
      <path d="M0 45 C42 66 75 58 110 37 S158 13 195 42 S245 77 285 46 S340 17 380 36 S418 50 440 45 C405 60 367 72 330 53 S276 28 240 44 S185 65 150 48 S62 31 0 45Z"/>
      <path d="M0 45 C45 18 77 66 120 49 S170 9 212 34 S265 66 306 49 S375 24 440 45 C390 56 353 51 309 56 S254 82 211 54 S151 37 120 57 S43 79 0 45Z"/>
    </g><path className="signal-baseline" d="M0 45 H440" fill="none" stroke="currentColor" strokeOpacity=".2"/>
  </svg>;
}

export function LiveSignal({signal, voiceActive, speaking, connecting, voiceAvailable, canStart, busy, composing, text, setText, onSend, onVoice, onKeyboard, onMore, onStop, getVolume, inputRef}: {
  signal: Signal; voiceActive: boolean; speaking: boolean; connecting: boolean; voiceAvailable: boolean; canStart: boolean; busy: boolean; composing: boolean; text: string;
  setText: (text: string) => void; onSend: () => void; onVoice: () => void; onKeyboard: () => void; onMore: () => void; onStop: () => void; getVolume: () => number;
  inputRef: React.RefObject<HTMLTextAreaElement | null>;
}) {
  return <div className={`live-signal-wrap state-${signal.kind} ${composing ? 'is-composing' : ''}`}>

    <div className="live-signal" data-testid="live-signal" data-state={signal.kind}>
      <div className="signal-status-icon"><SignalIcon kind={signal.kind}/></div>
      <div className="signal-copy"><strong role="status" aria-live="polite">{signal.label}</strong><span>{signal.description}</span>{voiceActive && <small>{speaking ? 'Agent audio · Interrupt by speaking' : 'Microphone active'}</small>}</div>
    {composing && <form className="chat-composer" onSubmit={event => {event.preventDefault(); onSend();}}>
      <label className="sr-only" htmlFor="message">Message</label><textarea ref={inputRef} id="message" rows={2} maxLength={2000} value={text} onChange={event => setText(event.target.value)} placeholder="Type your message…" disabled={!canStart || voiceActive || connecting} onKeyDown={event => {if (event.key === 'Enter' && !event.shiftKey) {event.preventDefault(); onSend();}}}/>
      {busy ? <button type="button" className="send-button" onClick={onStop} aria-label="Stop response"><Square size={17}/></button> : <button className="send-button" aria-label="Send message" disabled={!canStart || !text.trim() || voiceActive || connecting}><Send size={19}/></button>}
    </form>}
      {!composing && <SignalWave signal={signal} audioActive={voiceActive} getVolume={getVolume}/>}
      <div className="signal-controls">
        <button className={`round-button microphone ${voiceActive ? 'active' : ''}`} aria-label={voiceActive ? 'End voice' : 'Switch to voice'} title={voiceAvailable ? voiceActive ? 'End voice session' : 'Switch to voice' : 'Voice is not enabled for this session. Continue in chat.'} disabled={!canStart || connecting || (!voiceActive && (busy || !voiceAvailable))} onClick={onVoice}>{voiceActive ? <MicOff size={22}/> : <Mic size={22}/>}</button>
        <button className={`round-button ${composing ? 'selected' : ''}`} aria-label="Switch to chat" aria-pressed={composing} disabled={connecting} onClick={onKeyboard}><Keyboard size={23}/></button>
        {busy && !composing ? <button className="round-button" aria-label="Stop response" onClick={onStop}><Square size={18}/></button> : <button className="round-button" aria-label="More conversation controls" onClick={onMore}><MoreHorizontal size={24}/></button>}
      </div>
    </div>
  </div>;
}
