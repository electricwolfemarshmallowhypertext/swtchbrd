"""Fail-closed, source-grounded rendering of model-selected response facts."""
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .fixtures import CUSTOMERS


class Quote(BaseModel):
    model_config = ConfigDict(extra='forbid')
    chunk_id: str
    text: str = Field(min_length=20, max_length=500)


class Reply(BaseModel):
    model_config = ConfigDict(extra='forbid')
    kind: Literal['credentials', 'clarify', 'policy', 'account', 'status']
    state: Literal['NEW', 'VERIFIED', 'AWAITING_CONFIRMATION', 'REFUNDED', 'DENIED', 'ESCALATED', 'CANCELLED']
    verified: bool
    pending: bool
    amount_cents: int | None = None
    receipt: str | None = None
    policy_quotes: list[Quote] = Field(default_factory=list, max_length=4)


def facts(snapshot):
    s = snapshot['session']
    account = {k: v for k, v in CUSTOMERS[s['scenario']].items() if k not in {'email', 'pin'}} if s['verified'] else None
    if account:
        account['transaction_id'] = 'charge-002'  # The existing account-scoped mock transaction contract.
    return {'state': s['state'], 'verified': bool(s['verified']), 'pending': bool(s['pending']), 'pending_transaction_id': s['pending'], 'account': account, 'refunds': snapshot['refunds'], 'tickets': [{'id': t['id']} for t in snapshot['tickets']]}


def render_reply(reply: Reply, snapshot):
    s = snapshot['session']
    f = facts(snapshot)
    if (reply.state, reply.verified, reply.pending) != (f['state'], f['verified'], f['pending']):
        raise ValueError('Model response asserted state not present in backend records')
    refunds = snapshot['refunds']
    if reply.receipt is not None and reply.receipt not in [r['receipt'] for r in refunds]:
        raise ValueError('Model response invented a refund reference')
    amounts = [r['amount_cents'] for r in refunds] + ([f['account']['amount_cents']] if f['account'] else [])
    if reply.amount_cents is not None and reply.amount_cents not in amounts:
        raise ValueError('Model response invented an amount')
    if reply.kind == 'credentials':
        if s['verified']:
            raise ValueError('Model requested credentials for an already verified session')
        return 'Please provide your demo email and four-digit PIN so I can verify your account.'
    if reply.kind == 'clarify':
        return 'What looks wrong in your account, and what would you like help with?'
    if reply.kind == 'account':
        if not f['account']:
            raise ValueError('Model attempted to disclose an unverified account')
        return f"Your plan is {f['account']['tier']}. Your contract is {f['account']['contract'].replace('_', ' ')}."
    if reply.kind == 'policy':
        evidence = json.loads(s['evidence'] or '{}')
        chunks = {item.get('chunk_id'): item for item in evidence.get('evidence', [])}
        if not evidence.get('sufficient') or not reply.policy_quotes:
            raise ValueError('Model policy answer lacks retrieved evidence')
        selected = []
        for quote in reply.policy_quotes:
            item = chunks.get(quote.chunk_id)
            if not item or ' '.join(quote.text.split()) not in ' '.join(item['text'].split()):
                raise ValueError('Model policy answer contains an unsupported quotation')
            selected.append(f"{item['title']}: {quote.text}")
        return '\n\n'.join(selected)
    if refunds:
        r = refunds[-1]
        return f"Your simulated ${r['amount_cents']/100:.2f} refund is completed. Receipt {r['receipt']}."
    if s['state'] == 'CANCELLED':
        return 'The refund proposal is cancelled. No approval is pending and no refund was executed.'
    if s['pending']:
        return f"A simulated ${f['account']['amount_cents']/100:.2f} refund is awaiting approval. Say or type 'confirm refund' to authorize it."
    if snapshot['tickets']:
        return f"Simulated human-review ticket {snapshot['tickets'][-1]['id']} is recorded. No refund has been executed."
    if s['state'] == 'DENIED':
        return 'The backend denied automatic refund eligibility. No refund has been executed.'
    return ('Identity is verified. ' if s['verified'] else 'Identity is not verified. ') + 'No refund eligibility or pending approval has been confirmed. No refund has been executed.'
