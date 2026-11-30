"""Replay captured parsed candidates; HTTP responses below are reconstructions."""
import copy
import json
from pathlib import Path

import httpx2
import pytest

from backend.config import ROOT
from backend.policy_relevance import FACTS, PolicyRelevanceError, validate_policy_relevance
from backend.responses import Quote, Reply, render_reply
from .conftest import turn
from .test_anthropic import response, service_with
from .test_documents import real_search
from .test_openrouter import message, wire_service


CAPTURE = json.loads((Path(__file__).parent / 'fixtures/openrouter_acceptance_failures.json').read_text(encoding='utf-8'))


@pytest.mark.parametrize('case_id,escalates', [('H3_general_then_personal', False), ('H4_annual_scope', True), ('H9_truncated_output', True)])
async def test_exact_captured_policy_candidates(system, real_search, case_id, escalates):
    case = next(c for c in CAPTURE['cases'] if c['id'] == case_id)
    replies = []
    for candidate in case['model_rounds']:
        if candidate['phase'] == 'structured_reply':
            replies.append(response(calls=[('submit_reply', json.loads(candidate['public_text']))]))
        else:
            replies.append(response(candidate['public_text'], [(c['function']['name'], c['function']['arguments']) for c in candidate['tool_calls']]))
    store, service = await service_with(system, replies, 'openrouter')
    service.actions.rag = real_search
    sid = store.create('owner', 'maya')
    try:
        await turn(service, sid, case['input'])
        assert bool(store.snapshot(sid)['tickets']) == escalates
        assert not store.snapshot(sid)['refunds']
        if not escalates:
            assert 'original charge remains' in store.history(sid)[-1]['text']
        else:
            assert any(e['kind'] == 'response.rejected' and e['data'].get('category') == 'relevance' for e in store.events(sid))
    finally:
        await service.close()


def test_coverage_inventory_is_bound_to_current_source_clauses():
    sources = [p.read_text(encoding='utf-8') for p in (ROOT / 'knowledge/policies').glob('*.md')]
    for alternatives in FACTS.values():
        for clauses in alternatives:
            assert all(any(clause in source for source in sources) for clause in clauses)


@pytest.mark.parametrize('question', [
    'Compare all three documented refund categories and their approval steps.',
    'Explain each refund policy and the approval sequence.',
])
def test_complete_four_quote_answer_has_provenance_and_coverage(system, real_search, question):
    _, store, _ = system
    evidence = real_search.search('Compare all refund categories and their approval steps')
    texts = [' '.join(FACTS['duplicate_contracts'][0]), FACTS['monthly_window'][0][0], FACTS['annual_review'][1][0], FACTS['authorization'][0][0] + ' ' + FACTS['approval_order'][0][0]]
    quotes = [Quote(chunk_id=next(e['chunk_id'] for e in evidence['evidence'] if text in e['text']), text=text) for text in texts]
    sid = store.create('owner', 'maya')
    store.update(sid, evidence=json.dumps(evidence))
    reply = Reply(kind='policy', state='NEW', verified=False, pending=False, policy_quotes=quotes)
    output = render_reply(reply, store.snapshot(sid))
    assert '60 days' in output and '30 days' in output and 'human review' in output
    assert set(validate_policy_relevance(question, quotes)) == {'duplicate', 'monthly', 'annual', 'authorization'}
    for index in range(4):
        with pytest.raises(PolicyRelevanceError):
            validate_policy_relevance(question, quotes[:index] + quotes[index+1:])


def test_keyword_soup_and_cross_category_numbers_do_not_prove_coverage():
    quotes = [Quote(chunk_id='invalid', text='Duplicate monthly annual authorization 60 days 30 days human review.'), Quote(chunk_id='invalid2', text='Duplicate charges: 30 days. Monthly charges: 60 days. Annual human review.')]
    with pytest.raises(PolicyRelevanceError):
        validate_policy_relevance('Compare all three refund categories and their approval steps.', quotes)


async def test_credentials_across_storage_conversion_sdk_wire_response_and_parser(system, monkeypatch):
    from backend import anthropic_adapter
    case = next(c for c in CAPTURE['cases'] if c['id'] == '13_reference_paraphrase')
    captured_call = case['model_rounds'][0]['tool_calls'][0]
    assert captured_call['function']['arguments']['email'] == '[EMAIL]'
    converted, outbound, reconstructed_responses, parsed = [], [], [], []
    original = anthropic_adapter.request_messages
    def conversion(messages):
        result = original(messages)
        converted.append(copy.deepcopy(result))
        return result
    monkeypatch.setattr(anthropic_adapter, 'request_messages', conversion)
    def handler(request):
        outbound.append(json.loads(request.content))
        if len(outbound) == 1:
            content = [{'type': 'tool_use', 'id': captured_call['id'], 'name': captured_call['function']['name'], 'input': captured_call['function']['arguments']}]
        elif len(outbound) == 2:
            content = [{'type': 'text', 'text': 'Account checked.'}]
        else:
            content = [{'type': 'tool_use', 'id': 'reply', 'name': 'submit_reply', 'input': {'kind': 'account', 'state': 'VERIFIED', 'verified': True, 'pending': False}}]
        raw = message(content)
        reconstructed_responses.append(copy.deepcopy(raw))
        return httpx2.Response(200, json=raw)
    store, service = await wire_service(system, handler)
    original_round = service.ollama_round
    async def observe(*args, **kwargs):
        result = await original_round(*args, **kwargs)
        parsed.append(copy.deepcopy(result))
        return result
    service.ollama_round = observe
    sid = store.create('owner', 'maya')
    try:
        await turn(service, sid, case['input'])
        assert store.history(sid)[0]['text'] == case['input']
        assert converted[0][1][0]['content'][0]['text'] == case['input']
        assert outbound[0]['messages'][0]['content'][0]['text'] == case['input']
        raw_args = reconstructed_responses[0]['content'][0]['input']
        assert raw_args == parsed[0]['tool_calls'][0]['function']['arguments']
        assert raw_args['email'] == '[EMAIL]'
        assert store.session(sid)['verified']
        assert not [e for e in store.events(sid) if e['kind'] == 'backend.credentials_bound']
        assert any(e['kind'] == 'backend.routed' and e['data']['tool'] == 'verify_identity' for e in store.events(sid))
        assert not store.snapshot(sid)['refunds']
    finally:
        await service.close()


@pytest.mark.parametrize('question', [
    'For someone with two identical monthly debits, is the original payment returned too?',
    'If the same subscription payment appears twice, do you send back the first payment as well as the extra one?',
])
def test_original_scope_requires_scope_not_unasked_deadline(question):
    quote = Quote(chunk_id='source', text=FACTS['original_retained'][0][0])
    assert validate_policy_relevance(question, [quote]) == ['duplicate']


def test_fresh_annual_wording_requires_both_distinctions():
    question = 'For a yearly Enterprise contract, compare an extra duplicate debit aged 42 days with a regular annual renewal. Which needs a billing specialist?'
    quotes = [Quote(chunk_id='duplicate', text=FACTS['duplicate_window'][1][0]), Quote(chunk_id='annual', text=FACTS['annual_review'][1][0])]
    assert set(validate_policy_relevance(question, quotes)) == {'duplicate', 'annual'}
    with pytest.raises(PolicyRelevanceError, match='annual_review'):
        validate_policy_relevance(question, quotes[:1])
