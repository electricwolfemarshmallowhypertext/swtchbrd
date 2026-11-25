"""Conservative topic/coverage checks for the small synthetic refund corpus.

These checks are separate from source quotation validation, not a general semantic judge.
"""
import re


class PolicyRelevanceError(ValueError):
    pass


def validate_policy_relevance(question, quotes):
    question = question.lower()
    answer = ' '.join(q.text for q in quotes).lower()
    if re.search(r'\b(vat|tax|exemption|crypto\w*|jurisdiction|statutory|privacy|erasure)\b|payment card|data retention', question):
        raise PolicyRelevanceError('The question requests a topic outside the synthetic refund corpus')
    topics = []
    if re.search(r'(?<!non-)\bduplicate\b|double (?:charge|payment)|charged twice', question):
        topics.append(('duplicate', r'(?<!non-)\bduplicate\b'))
    if re.search(r'\b(monthly|ordinary|regular|standard)\b', question):
        topics.append(('monthly', r'\bmonthly\b'))
    if re.search(r'\b(annual|enterprise)\b', question):
        topics.append(('annual', r'\b(annual|enterprise)\b'))
    if re.search(r'\b(approval|authorize|authorisation|authorization|confirmation|identity)\b', question):
        topics.append(('authorization', r'\b(confirm\w*|authoriz\w*|identity)\b'))
    if not topics:
        if not re.search(r'\b(refund\w*|reimburs\w*)\b', question):
            raise PolicyRelevanceError('No supported refund-policy topic was identified')
        topics.append(('refund', r'\brefund\w*\b'))
    for name, pattern in topics:
        if not re.search(pattern, answer):
            raise PolicyRelevanceError(f'The quoted answer does not cover the requested {name} topic')
    if re.search(r'\b(days?|deadline|window|limit)\b|how long', question):
        for name, days in [('duplicate', 60), ('monthly', 30)]:
            if name in [n for n, _ in topics] and not re.search(rf'\b{days}\s+days\b', answer):
                raise PolicyRelevanceError(f'The quoted answer omits the documented {name} window')
    return [name for name, _ in topics]
