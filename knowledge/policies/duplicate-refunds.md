+++
document_id = "duplicate-refunds"
policy_id = "duplicate-v1"
title = "Duplicate charge refunds"
version = "1"
synthetic = true
+++

# Synthetic support document: duplicate charge refunds

## Eligibility and refund scope

Verified duplicate subscription billing charges can be refunded in full within 60 days of the charge. This applies to all subscription tiers and contracts. Only the extra duplicate transaction is refundable; the original charge remains.

The duplicate-charge rule also applies to verified duplicate charges on annual locked Enterprise contracts. Non-duplicate charges on those contracts follow the annual contract review policy instead.

## Identity and authorization

Customer identity and explicit refund confirmation are required. Verification, applicable policy evidence, and an eligibility check precede the request for authorization. An eligible charge is a proposed refund until the customer explicitly confirms it.

The action backend determines the refund amount from the disputed transaction. A completed refund has a recorded receipt. Retrying that same completed transaction returns its existing receipt rather than issuing a second refund.
