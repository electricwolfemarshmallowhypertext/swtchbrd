import {expect, test} from '@playwright/test';
import {deriveSignal, toolRuns} from '../src/liveSignal';
import type {Snapshot, Trace} from '../src/types';

const snapshot = (): Snapshot => ({session: {id: 'test', scenario: 'maya', state: 'NEW', verified: 0, pending: null, evidence: null, fault: null, created: 1}, messages: [], refunds: [], tickets: [], spend: []});
const event = (id: number, kind: string, data: Trace['data'] = {}, trace = 'turn-1'): Trace => ({id, kind, data, trace, created: id});
const signal = (events: Trace[], state = snapshot(), extra: Partial<Parameters<typeof deriveSignal>[0]> = {}) => deriveSignal({snapshot: state, events, busy: false, typing: false, voiceActive: false, speaking: false, connecting: false, cancelled: false, error: '', ...extra});

test('a completed conversational response is not a resolved action', () => {
  expect(signal([event(1, 'turn.started'), event(2, 'turn.finished', {status: 'complete'})]).kind).toBe('ready');
  const pending = snapshot(); pending.session.pending = 'charge-002';
  expect(signal([event(1, 'turn.started'), event(2, 'turn.finished', {status: 'complete'})], pending).kind).toBe('awaiting');
});

test('withdrawn refund remains cancelled after reload without pending approval', () => {
  const state = snapshot(); state.session.state = 'CANCELLED';
  expect(signal([], state).kind).toBe('cancelled');
  expect(signal([], state).description).toContain('No pending approval');
});

test('new requests cannot inherit a previous refund success while awaiting their trace', () => {
  const state = snapshot(); state.session.state = 'REFUNDED';
  state.refunds = [{receipt: 'REF-test', transaction_id: 'charge-002', amount_cents: 2900, created: 3}];
  const history = [event(1, 'turn.started'), event(2, 'tool.completed', {tool: 'execute_refund', result: {refunded: true, amount_cents: 2900}}), event(4, 'turn.finished', {status: 'complete'})];
  expect(signal(history, state).kind).toBe('resolved');
  expect(signal(history, state, {busy: true, activeTrace: ''}).kind).toBe('thinking');
  expect(signal([...history, event(5, 'turn.started', {}, 'turn-2')], state).kind).toBe('thinking');
});

test('active tools, failed tools and successful recovery remain distinct', () => {
  const events = [event(1, 'turn.started'), event(2, 'tool.started', {tool: 'execute_refund'})];
  expect(signal(events).kind).toBe('acting');
  events.push(event(3, 'tool.failed', {tool: 'execute_refund', latency_ms: 231, result: {error: 'Timeout after commit'}}));
  expect(signal(events).kind).toBe('failed');
  expect(signal([...events, event(4, 'turn.finished', {status: 'complete'})]).kind).toBe('failed');
  events.push(event(4, 'tool.started', {tool: 'execute_refund'}));
  expect(signal(events).kind).toBe('acting');
  events.push(event(5, 'tool.completed', {tool: 'execute_refund', latency_ms: 120, result: {refunded: true, amount_cents: 2900, duplicate_prevented: true}}));
  expect(signal(events).kind).toBe('resolved');
  expect(toolRuns(events).map(run => [run.status, run.duration])).toEqual([['failed', 231], ['completed', 120]]);
});

test('interruption preserves committed receipts without presenting the response as resolved', () => {
  const state = snapshot(); state.refunds = [{receipt: 'REF-test', transaction_id: 'charge-002', amount_cents: 2900, created: 3}];
  const events = [event(1, 'turn.started'), event(2, 'tool.started', {tool: 'execute_refund'}), event(4, 'turn.interrupted')];
  expect(signal(events, state).kind).toBe('cancelled');
  expect(toolRuns(events)[0].status).toBe('cancelled');
  expect(state.refunds).toHaveLength(1);
});

test('policy escalation and denied eligibility are never resolved', () => {
  const events = [event(1, 'turn.started'), event(2, 'tool.completed', {tool: 'retrieve_policy', result: {sufficient: false, escalation: {ticket_id: 'TKT-test'}}})];
  expect(signal(events)).toMatchObject({kind: 'escalated', description: 'Human assistance required · TKT-test'});
  const state = snapshot(); state.session.state = 'DENIED';
  expect(signal([], state).kind).toBe('denied');
});

test('provider failure is reported immediately before turn completion arrives', () => {
  expect(signal([event(1, 'turn.started'), event(2, 'turn.failed', {message: 'Provider unavailable'})]).kind).toBe('failed');
});
