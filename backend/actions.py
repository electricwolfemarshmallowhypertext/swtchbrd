import json
import time
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from .fixtures import CUSTOMERS, policy_for


class State(StrEnum):
    NEW = 'NEW'
    VERIFIED = 'VERIFIED'
    AWAITING_CONFIRMATION = 'AWAITING_CONFIRMATION'
    REFUNDED = 'REFUNDED'
    DENIED = 'DENIED'
    ESCALATED = 'ESCALATED'
    CANCELLED = 'CANCELLED'


class Arguments(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Identity(Arguments):
    email: str = Field(max_length=120)
    pin: str = Field(pattern=r'^\d{4}$')


class Query(Arguments):
    question: str = Field(min_length=1, max_length=1000)


class Transaction(Arguments):
    transaction_id: str = Field(default='charge-002', max_length=50)


class Escalation(Arguments):
    reason: str = Field(min_length=1, max_length=300)


class Cancel(Arguments):
    pass


TOOLS = {
    'verify_identity': (Identity, 'Verify the mock account using the email and four-digit demo PIN supplied by the customer. Never invent credentials.'),
    'retrieve_policy': (Query, 'Retrieve subscription/refund policy evidence. Always retrieve before answering policy questions or checking eligibility. Low confidence automatically escalates.'),
    'check_eligibility': (Transaction, 'Check the disputed transaction against code-enforced policy after identity and retrieval. Produces a pending refund requiring explicit confirmation.'),
    'execute_refund': (Transaction, 'Execute the pending mock refund only after the customer explicitly confirms. Idempotent per session and transaction.'),
    'create_escalation': (Escalation, 'Create a structured human-review ticket for unknown policy, contract review, or tool failure. Never promise approval.'),
    'cancel_refund': (Cancel, 'Withdraw the pending refund proposal. Never reverses an already committed refund.'),
}


class Actions:
    def __init__(self, store, rag):
        self.store, self.rag = store, rag

    def escalate(self, sid: str, reason: str) -> dict:
        state = self.store.session(sid)
        details = {'reason': reason, 'scenario': state['scenario'], 'identity_verified': bool(state['verified']), 'previous_state': state['state'], 'pending_transaction': state['pending'], 'evidence': json.loads(state['evidence'] or '{}'), 'status': 'open', 'simulated': True}
        with self.store.db() as db:
            existing = db.execute('SELECT id FROM tickets WHERE session_id=? AND reason=?', (sid, reason)).fetchone()
            ticket_id = existing['id'] if existing else 'TKT-' + uuid4().hex[:8].upper()
            if not existing:
                db.execute('INSERT INTO tickets VALUES(?,?,?,?,?)', (ticket_id, sid, reason, json.dumps(details), time.time()))
            db.execute("UPDATE sessions SET state='ESCALATED' WHERE id=?", (sid,))
        return {'ticket_id': ticket_id, **details}

    def run(self, sid: str, name: str, args: dict, confirmed: bool = False) -> dict:
        if name not in TOOLS:
            return {'error': 'Unknown tool'}
        args = TOOLS[name][0].model_validate(args).model_dump()
        s = self.store.session(sid)
        c = CUSTOMERS[s['scenario']]
        if name == 'cancel_refund':
            with self.store.db() as db:
                db.execute('BEGIN IMMEDIATE')
                current = db.execute('SELECT pending,state FROM sessions WHERE id=?', (sid,)).fetchone()
                if current['pending']:
                    db.execute("UPDATE sessions SET pending=NULL,state='CANCELLED' WHERE id=?", (sid,))
                    return {'cancelled': True, 'transaction_id': current['pending'], 'simulated': True}
                return {'cancelled': current['state'] == 'CANCELLED', 'reason': 'No pending refund proposal; recorded refunds are unchanged'}
        if name == 'verify_identity':
            if s['attempts'] >= 5:
                return {'error': 'Demo identity attempts exhausted', **self.escalate(sid, 'Identity verification failed repeatedly')}
            if args['email'].strip().lower() != c['email'] or args['pin'] != c['pin']:
                self.store.update(sid, attempts=s['attempts'] + 1)
                return {'verified': False, 'error': 'Email and demo PIN did not match this account'}
            self.store.update(sid, verified=1, state=s['state'] if s['verified'] else State.VERIFIED)
            return {'verified': True, 'customer': c['name'], 'tier': c['tier'], 'contract': c['contract'], 'transaction_id': 'charge-002', 'amount_cents': c['amount_cents'], 'age_days': c['age_days'], 'duplicate': c['duplicate']}
        if name == 'retrieve_policy':
            if s['fault'] == 'retrieval':
                self.store.update(sid, fault=None, evidence=None)
                raise RuntimeError('Simulated policy service timeout')
            result = {**self.rag.search(args['question']), 'query': args['question']}
            self.store.update(sid, evidence=json.dumps(result))
            if not result['sufficient']:
                result['escalation'] = self.escalate(sid, 'Insufficient policy evidence')
            return result
        if name == 'create_escalation':
            return self.escalate(sid, args['reason'])
        if not s['verified']:
            return {'error': 'Identity verification required'}
        if args['transaction_id'] != 'charge-002':
            return {'error': 'Transaction does not belong to this demo account'}
        evidence = json.loads(s['evidence'] or '{}')
        policy = policy_for(c)
        if not evidence.get('sufficient') or policy['id'] not in [p['id'] for p in evidence.get('evidence', [])]:
            return {'error': 'Applicable policy evidence required'}
        eligible = c['age_days'] <= policy['days']
        if name == 'check_eligibility':
            if not eligible:
                self.store.update(sid, state=State.DENIED, pending=None)
                result = {'eligible': False, 'policy_id': policy['id'], 'evidence': policy['text'], 'reason': 'Annual contract requires human review' if policy['days'] == 0 else f"Charge is {c['age_days']} days old; policy limit is {policy['days']} days"}
                if policy['days'] == 0:
                    result['escalation'] = self.escalate(sid, 'Annual contract requires human review')
                return result
            with self.store.db(write=False) as db:
                receipt = db.execute('SELECT * FROM refunds WHERE session_id=? AND transaction_id=?', (sid, args['transaction_id'])).fetchone()
            if receipt:
                return {'eligible': False, 'already_refunded': True, 'receipt': receipt['receipt']}
            self.store.update(sid, state=State.AWAITING_CONFIRMATION, pending=args['transaction_id'])
            return {'eligible': True, 'confirmation_required': True, 'transaction_id': args['transaction_id'], 'amount_cents': c['amount_cents'], 'policy_id': policy['id'], 'evidence': policy['text']}
        if name == 'execute_refund':
            # Eligibility is recomputed here. The LLM cannot override policy or the amount.
            if not eligible or not confirmed:
                return {'error': 'Eligible transaction and explicit customer confirmation required'}
            with self.store.db() as db:
                db.execute('BEGIN IMMEDIATE')
                old = db.execute('SELECT * FROM refunds WHERE session_id=? AND transaction_id=?', (sid, args['transaction_id'])).fetchone()
                if old:
                    db.execute("UPDATE sessions SET state='REFUNDED', pending=NULL WHERE id=?", (sid,))
                    return {'refunded': True, 'duplicate_prevented': True, 'receipt': old['receipt'], 'amount_cents': old['amount_cents'], 'simulated': True}
                if s['pending'] != args['transaction_id']:
                    return {'error': 'No matching pending refund'}
                receipt = 'REF-' + uuid4().hex[:10].upper()
                db.execute('INSERT INTO refunds VALUES(?,?,?,?,?)', (sid, args['transaction_id'], receipt, c['amount_cents'], time.time()))
                db.execute("UPDATE sessions SET state='REFUNDED', pending=NULL WHERE id=?", (sid,))
            if s['fault'] == 'refund_after_commit':
                self.store.update(sid, fault=None)
                raise RuntimeError('Simulated timeout after refund commit; retry safely to recover receipt')
            return {'refunded': True, 'receipt': receipt, 'amount_cents': c['amount_cents'], 'simulated': True}
        raise ValueError('Unhandled action')
