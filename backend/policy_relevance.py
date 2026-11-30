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
    all_categories = bool(re.search(r'\b(?:all|three|3)\b.{0,40}\b(?:categor\w*|polic\w*)\b', question))
    duplicate = bool(re.search(r'(?<!non-)\bduplicate\b|double (?:charge|payment)|charged twice|two identical', question))
    ordinary = bool(re.search(r'\b(?:ordinary|regular|standard|non-duplicate|normal renewal)\b', question))
    if duplicate or all_categories:
        topics.append(('duplicate', r'(?<!non-)\bduplicate\b'))
    if all_categories or (ordinary and ('monthly' in question or not re.search(r'\b(annual|enterprise)\b', question))) or ('monthly' in question and not duplicate):
        topics.append(('monthly', r'\bmonthly\b'))
    if all_categories or re.search(r'\b(annual|enterprise)\b', question):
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
    if duplicate and 'original' in question and not re.search(r'original charge remains', answer):
        raise PolicyRelevanceError('The quoted answer omits whether the original charge remains')
    if all_categories or (duplicate and ordinary and re.search(r'\b(annual|enterprise)\b', question)):
        if not re.search(r'non-duplicate.{0,100}annual|annual.{0,100}non-duplicate', answer) or not re.search(r'human review|billing specialist|contract review', answer):
            raise PolicyRelevanceError('The quoted answer omits non-duplicate annual contract review')
    if all_categories or re.search(r'\b(days?|deadline|window|limit|weeks?)\b|how long', question):
        for name, days in [('duplicate', 60), ('monthly', 30)]:
            if name in [n for n, _ in topics] and not re.search(rf'\b{days}\s+days\b', answer):
                raise PolicyRelevanceError(f'The quoted answer omits the documented {name} window')
    return [name for name, _ in topics]
