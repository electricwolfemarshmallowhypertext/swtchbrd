"""Explicit customer control requests take precedence over model decisions."""
import re


def refund_confirmation(text: str) -> bool:
    return bool(re.fullmatch(r'confirm\s+refund[.!]?', text.strip(), flags=re.I))


def wants_human(text: str) -> bool:
    text = text.lower().replace('’', "'")
    if re.search(r"(?:do not|don't|no need to|without)\s+(?:\w+\s+){0,4}(?:human|person|specialist|escalat)", text):
        return False
    return bool(re.search(r'\b(?:want|need|talk|speak|connect|transfer|send|hand|escalate)\b.{0,60}\b(?:human|person|specialist|representative)\b|\b(?:human|person|specialist|representative)\b\s+please\b', text))


def wants_withdrawal(text: str) -> bool:
    text = text.lower().replace('’', "'")
    if re.search(r"(?:do not|don't)\s+(?:cancel|withdraw|stop)", text):
        return False
    return bool(re.search(r'\b(?:withdraw|cancel|stop|revoke)\b.{0,70}\b(?:refund|propos\w*|request|action|approval|consent)\b|\b(?:changed my mind|do not return any money)\b', text))


def receipt_question(text: str) -> bool:
    text = text.lower()
    return 'policy' not in text and bool(re.search(r'\b(?:receipt|reference|confirmation code|refund status)\b', text))


def policy_query(text: str) -> str:
    text = re.sub(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', '', text)
    text = re.sub(r'\b(?:pin|code)\s*[:=]?\s*\d{4}\b', '', text, flags=re.I)
    text = re.sub(r'\b\d{4}\b', '', text)
    text = re.sub(r'\b(?:extra|repeated|double|duplicate)\s+(?:membership\s+)?(?:debit|payment|charge)s?\b', 'duplicate subscription charge refund', text, flags=re.I)
    text = re.sub(r'\bdebits?\b', 'subscription charge', text, flags=re.I)
    return ' '.join(text.split()).strip(' ;,.') or 'subscription support policy'


EMAIL_PATTERN = r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}'


def supplied_identity(history: list[dict]) -> dict | None:
    """Credential-only history; explicit complete corrections replace a prior pair."""
    emails, pins = set(), set()
    invalid_correction = False
    for message in history:
        if message['role'] != 'user':
            continue
        text = message.get('text', '').lower()
        addresses = set(re.findall(EMAIL_PATTERN, text))
        # Unrelated dates/numbers are not credential submissions.
        credential_input = addresses or re.search(r'\b(?:pin|credentials?)\b', text) or re.fullmatch(r'\s*\d{4}\s*[.!]?\s*', text)
        if not credential_input:
            continue
        numbers = set(re.findall(r'\b\d{4}\b', text))
        correction = re.match(r'\s*(?:correction|corrected credentials|replace credentials)\s*[:,-]?\s*', text)
        if correction:
            # A malformed replacement invalidates the old candidate; never reuse it.
            emails, pins = addresses, numbers
            invalid_correction = len(emails) != 1 or len(pins) != 1
        else:
            emails.update(addresses)
            pins.update(numbers)
    if not invalid_correction and len(emails) == len(pins) == 1:
        return {'email': next(iter(emails)), 'pin': next(iter(pins))}
    return None


def personal_account_request(text: str) -> bool:
    """Conservative routing for this demo; general policy questions need no identity."""
    text = re.sub(EMAIL_PATTERN, '', text.lower())
    text = re.sub(r'\b\d{4}\b', '', text)
    if re.search(r'\b(?:my|our)\s+(?:\w+\s+){0,2}(?:account|plan|subscription|billing|charge|payment|refund|renewal|contract)|\bmine\b|\bi (?:was charged|paid|have been charged)\b', text):
        return True
    if re.search(r'\b(?:policy|policies|general|someone|hypothetical|compare|comparison)\b', text):
        return False
    if re.search(r'\b(?:investigate|check)\b.{0,50}\b(?:account|billing|debit|charge|payment|subscription)\b|\brefund (?:please|me)\b', text):
        return True
    # Credential-only replies are an explicit verification step, not a policy request.
    remaining = re.sub(r'\b(?:email|pin|code|credentials|verify|identity|is|my|and|correction|corrected|replace)\b', '', text)
    return not re.search(r'\w', remaining)


def account_information_request(text: str) -> bool:
    return bool(re.search(r'\b(?:my|our)\s+(?:plan|billing interval|subscription tier|contract status)\b', text, re.I))
