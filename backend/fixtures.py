CUSTOMERS = {
    'maya': {'name': 'Maya Chen', 'email': 'maya@example.com', 'pin': '4242', 'tier': 'Pro', 'contract': 'monthly', 'amount_cents': 2900, 'age_days': 2, 'duplicate': True},
    'jordan': {'name': 'Jordan Ellis', 'email': 'jordan@example.com', 'pin': '1818', 'tier': 'Starter', 'contract': 'monthly', 'amount_cents': 1200, 'age_days': 45, 'duplicate': False},
    'alex': {'name': 'Alex Morgan', 'email': 'alex@example.com', 'pin': '9090', 'tier': 'Enterprise', 'contract': 'annual_locked', 'amount_cents': 19900, 'age_days': 7, 'duplicate': False},
}

POLICIES = [
    {'id': 'duplicate-v1', 'title': 'Duplicate charge refunds', 'text': 'Verified duplicate subscription billing charges can be refunded in full within 60 days of the charge. This applies to all subscription tiers and contracts. Only the extra duplicate transaction is refundable; the original charge remains. Customer identity and explicit refund confirmation are required.', 'days': 60},
    {'id': 'standard-v1', 'title': 'Standard subscription refunds', 'text': 'Non-duplicate subscription charges on monthly Starter and Pro plans can be refunded within 30 days of the charge. Charges older than 30 days are not eligible. Customer identity and explicit refund confirmation are required. Annual locked Enterprise contracts require human review.', 'days': 30},
    {'id': 'enterprise-v1', 'title': 'Annual contract review', 'text': 'Non-duplicate charges on annual locked Enterprise contracts cannot be automatically refunded. Escalate to a billing specialist for contract review. Do not promise a refund. Verified duplicate charges follow the duplicate charge policy.', 'days': 0},
]


def policy_for(customer: dict) -> dict:
    policy_id = 'duplicate-v1' if customer['duplicate'] else ('enterprise-v1' if customer['contract'] == 'annual_locked' else 'standard-v1')
    return next(p for p in POLICIES if p['id'] == policy_id)
