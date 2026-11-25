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
