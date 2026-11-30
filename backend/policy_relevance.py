"""Coverage of reviewed facts in the versioned synthetic corpus.

Query routing is deliberately bounded. This is not a general semantic judge.
Quotation provenance is checked separately before this coverage check runs.
"""
import re


class PolicyRelevanceError(ValueError):
    pass


# Each alternative contains complete source sentences that jointly support a fact.
# Tests bind these clauses to the checked-in corpus; changing policy requires review.
FACTS = {
    'duplicate_window': [
        ('Verified duplicate subscription billing charges can be refunded in full within 60 days of the charge.',),
        ('That policy applies to all subscription tiers and contracts and permits the extra duplicate transaction to be refunded within 60 days.',),
        ('Verified duplicate charges follow the duplicate charge refund policy, which allows the extra duplicate transaction to be refunded within 60 days while retaining the original charge.',),
    ],
    'duplicate_contracts': [
        ('Verified duplicate subscription billing charges can be refunded in full within 60 days of the charge.', 'This applies to all subscription tiers and contracts.'),
        ('The duplicate-charge rule also applies to verified duplicate charges on annual locked Enterprise contracts.',),
        ('That policy applies to all subscription tiers and contracts and permits the extra duplicate transaction to be refunded within 60 days.',),
    ],
    'original_retained': [
        ('Only the extra duplicate transaction is refundable; the original charge remains.',),
        ('The original charge remains.',),
        ('Verified duplicate charges follow the duplicate charge refund policy, which allows the extra duplicate transaction to be refunded within 60 days while retaining the original charge.',),
    ],
    'monthly_window': [
        ('Non-duplicate subscription charges on monthly Starter and Pro plans can be refunded within 30 days of the charge.',),
    ],
    'annual_review': [
        ('Non-duplicate charges on annual locked Enterprise contracts cannot be automatically refunded.', 'Escalate to a billing specialist for contract review.'),
        ('Annual locked Enterprise contracts require human review for non-duplicate charges.',),
    ],
    'authorization': [
        ('Customer identity and explicit refund confirmation are required.',),
        ('Customer identity and explicit refund confirmation are required before executing an eligible duplicate-charge refund.',),
    ],
    'approval_order': [
        ('Verification, applicable policy evidence, and an eligibility check precede the request for authorization.',),
        ('The applicable policy must be retrieved and eligibility checked before requesting approval.',),
    ],
}


def covered_facts(quotes):
    sentences = {sentence.strip().lower() for quote in quotes
                 for sentence in re.split(r'(?<=\.)\s+', ' '.join(quote.text.split()))}
    return {name for name, alternatives in FACTS.items()
            if any(all(sentence.lower() in sentences for sentence in alternative) for alternative in alternatives)}


def validate_policy_relevance(question, quotes):
    question = question.lower()
    if re.search(r'\b(vat|tax|exemption|crypto\w*|jurisdiction|statutory|privacy|erasure)\b|payment card|data retention', question):
        raise PolicyRelevanceError('The question requests a topic outside the synthetic refund corpus')
    all_categories = bool(re.search(r'\b(?:all|three|3|each)\b.{0,40}\b(?:categor\w*|polic\w*|kinds?)\b', question))
    duplicate = bool(re.search(r'(?<!non-)\bduplicate\b|double (?:charge|payment)|charged twice|two identical|same.{0,45}(?:twice|two times)|(?:extra|repeated) (?:subscription )?(?:debit|payment|charge)', question))
    ordinary = bool(re.search(r'\b(?:ordinary|regular|standard|non-duplicate|normal renewal)\b', question))
    annual = bool(re.search(r'\b(annual|enterprise|yearly)\b', question))
    monthly = all_categories or (ordinary and ('monthly' in question or not annual)) or ('monthly' in question and not duplicate)
    authorization = bool(re.search(r'\b(approval|authorize|authorisation|authorization|confirmation|identity)\b', question))
    original_scope = duplicate and bool(re.search(r'\boriginal\b|first (?:charge|payment|debit)', question))
    required, topics = set(), []
    if duplicate or all_categories:
        topics.append('duplicate')
        if not original_scope or all_categories or re.search(r'\b(days?|weeks?|deadline|window)\b', question):
            required.add('duplicate_window')
    if monthly:
        topics.append('monthly')
        required.add('monthly_window')
    if annual or all_categories:
        topics.append('annual')
        if duplicate or all_categories:
            required.add('duplicate_contracts')
        if ordinary or all_categories or not duplicate:
            required.add('annual_review')
    if original_scope:
        required.add('original_retained')
    if authorization:
        topics.append('authorization')
        required.update(('authorization', 'approval_order'))
    coverage = covered_facts(quotes)
    if not topics:
        if not re.search(r'\b(refund\w*|reimburs\w*)\b', question) or not coverage:
            raise PolicyRelevanceError('No supported refund-policy coverage was identified')
        topics.append('refund')
    missing = required - coverage
    if missing:
        raise PolicyRelevanceError('The quoted answer omits source-backed facts: ' + ', '.join(sorted(missing)))
    return topics
