"""Direct-mode tests for EvidenceJudge.

Run:  pytest tests/ -v     (requires: pip install genlayer-test)

Direct mode executes the contract in-process with mocked web/LLM calls,
so these tests cover storage, authorization, accounting, and verdict
parsing — not live validator consensus.
"""

CONTRACT = "contracts/evidence_judge.py"
MIN_DEPOSIT = 10**15  # 0.001 GEN in wei
DEPOSIT = 5 * 10**15  # 0.005 GEN

CLAIM = "The festival sold out all 500 tickets before noon."
EVIDENCE_URL = "https://example.com/festival-report"
EVIDENCE_BODY = (
    "Festival report: organizers confirmed all 500 tickets sold out "
    "by 11:30 in the morning, ahead of the noon deadline."
)


def hex_of(addr) -> str:
    if isinstance(addr, str):
        return addr
    as_hex = getattr(addr, "as_hex", None)
    if as_hex:
        return as_hex
    raw = getattr(addr, "as_bytes", addr)
    if isinstance(raw, (bytes, bytearray)):
        return "0x" + bytes(raw).hex()
    return str(addr)


def deploy(direct_deploy):
    return direct_deploy(CONTRACT, MIN_DEPOSIT)


def open_case_as(direct_vm, contract, creator, claimant_hex):
    direct_vm.sender = creator
    direct_vm.value = DEPOSIT
    case_id = contract.open_case(CLAIM, EVIDENCE_URL, claimant_hex)
    direct_vm.value = 0
    return case_id


def test_open_case_escrows_deposit(direct_vm, direct_deploy, direct_alice, direct_bob):
    contract = deploy(direct_deploy)
    case_id = open_case_as(direct_vm, contract, direct_alice, hex_of(direct_bob))

    assert case_id == "0"
    assert int(contract.get_case_count()) == 1
    assert int(contract.get_total_escrow()) == DEPOSIT
    case = contract.get_case(case_id)
    assert case["status"] == "OPEN"
    # Address.as_hex is EIP-55 checksummed; compare case-insensitively.
    assert case["creator"].lower() == hex_of(direct_alice).lower()
    assert case["claimant"].lower() == hex_of(direct_bob).lower()
    assert case["deposit_wei"] == str(DEPOSIT)


def test_open_case_rejects_bad_inputs(direct_vm, direct_deploy, direct_alice, direct_bob):
    contract = deploy(direct_deploy)
    direct_vm.sender = direct_alice

    # Below minimum deposit.
    direct_vm.value = MIN_DEPOSIT - 1
    with direct_vm.expect_revert("deposit below min_deposit"):
        contract.open_case(CLAIM, EVIDENCE_URL, hex_of(direct_bob))

    # Non-https evidence URL.
    direct_vm.value = DEPOSIT
    with direct_vm.expect_revert("evidence_url must start with https://"):
        contract.open_case(CLAIM, "http://example.com/x", hex_of(direct_bob))

    # Claimant equals creator.
    with direct_vm.expect_revert("claimant must differ from creator"):
        contract.open_case(CLAIM, EVIDENCE_URL, hex_of(direct_alice))

    # Malformed claimant address.
    with direct_vm.expect_revert("claimant is not a valid address"):
        contract.open_case(CLAIM, EVIDENCE_URL, "not-an-address")

    direct_vm.value = 0
    assert int(contract.get_case_count()) == 0
    assert int(contract.get_total_escrow()) == 0


def test_resolve_supported_pays_claimant(direct_vm, direct_deploy, direct_alice, direct_bob, direct_charlie):
    contract = deploy(direct_deploy)
    case_id = open_case_as(direct_vm, contract, direct_alice, hex_of(direct_bob))

    direct_vm.mock_web(r"example\.com/festival-report", {"status": 200, "body": EVIDENCE_BODY})
    direct_vm.mock_llm(
        r"impartial judge",
        'Verdict: {"supported": true, "reasoning": "Evidence states all 500 tickets sold out by 11:30, before noon."}',
    )

    # Resolution is permissionless: a third party triggers it.
    direct_vm.sender = direct_charlie
    status = contract.resolve(case_id)

    assert status == "RESOLVED_SUPPORTED"
    case = contract.get_case(case_id)
    assert case["supported"] is True
    assert "500 tickets" in case["reasoning"]
    assert int(contract.get_credit(hex_of(direct_bob))) == DEPOSIT
    assert int(contract.get_credit(hex_of(direct_alice))) == 0
    # Escrow total is unchanged until the winner withdraws.
    assert int(contract.get_total_escrow()) == DEPOSIT


def test_resolve_unsupported_refunds_creator(direct_vm, direct_deploy, direct_alice, direct_bob):
    contract = deploy(direct_deploy)
    case_id = open_case_as(direct_vm, contract, direct_alice, hex_of(direct_bob))

    direct_vm.mock_web(r"example\.com/festival-report", {"status": 200, "body": "Weather was sunny all weekend."})
    direct_vm.mock_llm(
        r"impartial judge",
        'Verdict: {"supported": false, "reasoning": "Evidence only mentions weather; nothing about ticket sales."}',
    )

    direct_vm.sender = direct_bob
    status = contract.resolve(case_id)

    assert status == "RESOLVED_UNSUPPORTED"
    assert int(contract.get_credit(hex_of(direct_alice))) == DEPOSIT
    assert int(contract.get_credit(hex_of(direct_bob))) == 0


def test_resolve_twice_reverts(direct_vm, direct_deploy, direct_alice, direct_bob):
    contract = deploy(direct_deploy)
    case_id = open_case_as(direct_vm, contract, direct_alice, hex_of(direct_bob))

    direct_vm.mock_web(r"example\.com/festival-report", {"status": 200, "body": EVIDENCE_BODY})
    direct_vm.mock_llm(r"impartial judge", 'Verdict: {"supported": true, "reasoning": "Sold out by 11:30."}')
    contract.resolve(case_id)

    with direct_vm.expect_revert("case is not open"):
        contract.resolve(case_id)


def test_cancel_refunds_creator_only(direct_vm, direct_deploy, direct_alice, direct_bob):
    contract = deploy(direct_deploy)
    case_id = open_case_as(direct_vm, contract, direct_alice, hex_of(direct_bob))

    direct_vm.sender = direct_bob
    with direct_vm.expect_revert("only the creator can cancel"):
        contract.cancel_case(case_id)

    direct_vm.sender = direct_alice
    contract.cancel_case(case_id)
    assert contract.get_case(case_id)["status"] == "CANCELLED"
    assert int(contract.get_credit(hex_of(direct_alice))) == DEPOSIT

    with direct_vm.expect_revert("case is not open"):
        contract.cancel_case(case_id)


def test_withdraw_pays_credit_once(direct_vm, direct_deploy, direct_alice, direct_bob):
    contract = deploy(direct_deploy)
    case_id = open_case_as(direct_vm, contract, direct_alice, hex_of(direct_bob))

    direct_vm.mock_web(r"example\.com/festival-report", {"status": 200, "body": EVIDENCE_BODY})
    direct_vm.mock_llm(r"impartial judge", 'Verdict: {"supported": true, "reasoning": "Sold out by 11:30."}')
    contract.resolve(case_id)

    direct_vm.sender = direct_bob
    paid = contract.withdraw()
    assert int(paid) == DEPOSIT
    assert int(contract.get_credit(hex_of(direct_bob))) == 0
    assert int(contract.get_total_escrow()) == 0

    with direct_vm.expect_revert("no credit to withdraw"):
        contract.withdraw()


def test_unknown_case_reverts(direct_vm, direct_deploy, direct_alice):
    contract = deploy(direct_deploy)
    direct_vm.sender = direct_alice
    with direct_vm.expect_revert("unknown case_id"):
        contract.get_case("99")
    with direct_vm.expect_revert("unknown case_id"):
        contract.resolve("99")


def test_validator_agrees_on_clear_evidence(direct_vm, direct_deploy, direct_alice, direct_bob):
    contract = deploy(direct_deploy)
    case_id = open_case_as(direct_vm, contract, direct_alice, hex_of(direct_bob))

    direct_vm.mock_web(r"example\.com/festival-report", {"status": 200, "body": EVIDENCE_BODY})
    direct_vm.mock_llm(r"impartial judge", 'Verdict: {"supported": true, "reasoning": "All 500 tickets sold out by 11:30."}')
    contract.resolve(case_id)

    # Re-run the captured validator logic with equivalent mocks:
    # same verdict, differently worded reasoning (the EqComparative
    # template call is handled by tests/conftest.py).
    direct_vm.clear_mocks()
    direct_vm.mock_web(r"example\.com/festival-report", {"status": 200, "body": EVIDENCE_BODY})
    direct_vm.mock_llm(r"impartial judge", 'Verdict: {"supported": true, "reasoning": "Page confirms a complete sell-out before midday."}')
    assert direct_vm.run_validator() is True


def test_validator_disagrees_on_opposite_verdict(direct_vm, direct_deploy, direct_alice, direct_bob):
    contract = deploy(direct_deploy)
    case_id = open_case_as(direct_vm, contract, direct_alice, hex_of(direct_bob))

    direct_vm.mock_web(r"example\.com/festival-report", {"status": 200, "body": EVIDENCE_BODY})
    direct_vm.mock_llm(r"impartial judge", 'Verdict: {"supported": true, "reasoning": "All 500 tickets sold out by 11:30."}')
    contract.resolve(case_id)

    # Validator re-runs the judge and reaches the opposite verdict:
    # the comparative principle must reject agreement.
    direct_vm.clear_mocks()
    direct_vm.mock_web(r"example\.com/festival-report", {"status": 200, "body": EVIDENCE_BODY})
    direct_vm.mock_llm(r"impartial judge", 'Verdict: {"supported": false, "reasoning": "Page does not prove the sell-out time."}')
    assert direct_vm.run_validator() is False
