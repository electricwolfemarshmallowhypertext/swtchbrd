import {Check, CircleAlert, LoaderCircle, X, Zap} from 'lucide-react';
import {durationLabel, resultSummary} from '../liveSignal';
import type {ToolRun} from '../types';

export function Workflow({runs}: {runs: ToolRun[]}) {
  if (!runs.length) return null;
  const completed = runs.filter(run => run.status === 'completed').length;
  const running = runs.some(run => run.status === 'running');
  const failed = runs.some(run => run.status === 'failed');
  const cancelled = runs.some(run => run.status === 'cancelled');
  const duration = runs.every(run => run.duration !== undefined) ? runs.reduce((sum, run) => sum + (run.duration ?? 0), 0) : undefined;
  return <section className={`workflow-card ${running ? 'is-running' : ''}`} aria-label="Tool execution workflow">
    <header><span><Zap size={16}/><strong>{running ? 'Running workflow…' : cancelled ? 'Workflow interrupted' : failed ? 'Workflow · failure recorded' : 'Workflow completed'}</strong></span><small>{completed} of {runs.length} completed{duration !== undefined && ` · ${durationLabel(duration)} tool time`}</small></header>
    <ol>{runs.map(run => <li key={run.id} className={`tool-row ${run.status}`}><span className="tool-status" aria-label={run.status}>{run.status === 'completed' ? <Check size={14}/> : run.status === 'running' ? <LoaderCircle size={14}/> : run.status === 'cancelled' ? <X size={14}/> : <CircleAlert size={14}/>}</span><div><strong>{run.name}</strong><p>{resultSummary(run.name, run.result)}</p></div><span className="tool-duration">{run.status === 'running' ? 'Running' : run.status === 'cancelled' ? 'Cancelled' : durationLabel(run.duration)}</span></li>)}</ol>
  </section>;
}
