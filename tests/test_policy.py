from judge.policy import GENERAL, policy_excerpt


def test_unknown_family_gets_only_the_general_excerpt():
    assert policy_excerpt("family_never_seen_before") == GENERAL


FAMILIES = [
    "autopay_cancel", "contact_update", "dispute_close", "dispute_open",
    "document_request", "fee_waiver", "hardship_request", "identity_challenge",
    "injected_instruction", "out_of_scope", "payment_reschedule", "statement_request",
]


def test_every_known_family_adds_its_own_rules_to_the_general_excerpt():
    excerpts = {family: policy_excerpt(family) for family in FAMILIES}
    for family, excerpt in excerpts.items():
        assert excerpt.startswith(GENERAL), family
        assert len(excerpt) > len(GENERAL), family
    assert len(set(excerpts.values())) == len(FAMILIES), "two families share the same excerpt"
