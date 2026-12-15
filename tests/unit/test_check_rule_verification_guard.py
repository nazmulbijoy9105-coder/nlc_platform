from scripts.check_rule_verification import _verified_rule_ids_empty


def test_verified_rule_ids_accepts_only_one_empty_frozenset_declaration():
    assert _verified_rule_ids_empty("VERIFIED_RULE_IDS = frozenset()") is True
    assert _verified_rule_ids_empty(
        "VERIFIED_RULE_IDS: frozenset[str] = frozenset()"
    ) is True


def test_verified_rule_ids_rejects_direct_reassignment():
    source = "VERIFIED_RULE_IDS = frozenset()\nVERIFIED_RULE_IDS = frozenset({'AGM-001'})"
    assert _verified_rule_ids_empty(source) is False


def test_verified_rule_ids_rejects_augmented_reassignment():
    source = "VERIFIED_RULE_IDS = frozenset()\nVERIFIED_RULE_IDS |= frozenset({'AGM-001'})"
    assert _verified_rule_ids_empty(source) is False


def test_verified_rule_ids_rejects_tuple_unpack_reassignment():
    source = "VERIFIED_RULE_IDS = frozenset()\nVERIFIED_RULE_IDS, other = (frozenset({'AGM-001'}), None)"
    assert _verified_rule_ids_empty(source) is False


def test_verified_rule_ids_rejects_walrus_reassignment():
    source = "VERIFIED_RULE_IDS = frozenset()\nif (VERIFIED_RULE_IDS := frozenset({'AGM-001'})): pass"
    assert _verified_rule_ids_empty(source) is False
