import base64
import random
import sys

sys.path.insert(0, "src")
from orbitreceipt import (BudgetGuard, Receipt, plan_split, split_exact,
                          stroops_to_xlm, verify_against_horizon, xlm_to_stroops)

PAYER = "GD3C77UXKJOQB2DWJKWYWJHNP4BXZLJFUWGSFXXFRHQ2W6GGRYVOYJPE"
ALICE = "GAVNWVGHKTJAOQBAI27E5WO5MI2MPZVDLUGIVH737LEDGM63VM3IWZX4"
BOB = "GDIRX7BGTKGNQB63L4SDEGAFOPWDYTDN3ZS2TWOONVAOACDGE3BEA3GN"
CAROL = "GB3UJT52GCLHUWIRZX6OJBD3GSIGLYFRYZYIXKE3BYHDX23APGZU6FP5"


def test_parse_exact():
    assert xlm_to_stroops("10.0000001") == 100_000_001
    assert xlm_to_stroops("0.0000001") == 1
    assert stroops_to_xlm(100_000_001) == "10.0000001"
    assert stroops_to_xlm(0) == "0"
    for bad in ["1.00000001", "-1", "1e3", "", "1.2.3", ".5", "1.", " 1"]:
        try:
            xlm_to_stroops(bad); raise AssertionError(bad)
        except ValueError:
            pass


def test_split_fuzz_exact_and_fair():
    rng = random.Random(42)
    for _ in range(20_000):
        total = rng.randrange(0, 10**12)
        weights = [rng.randrange(1, 1000) for _ in range(rng.randrange(1, 12))]
        parts = split_exact(total, weights)
        assert sum(parts) == total                      # never loses a stroop
        wsum = sum(weights)
        for p, w in zip(parts, weights):                # within 1 stroop of fair
            assert abs(p * wsum - total * w) < wsum
        assert split_exact(total, weights) == parts     # deterministic


def test_split_awkward_amounts():
    assert split_exact(100_000_001, [1, 1, 1]) == [33_333_334, 33_333_334, 33_333_333]
    assert split_exact(10, [1, 1, 1]) == [4, 3, 3]
    assert split_exact(1_000_000_000, [50, 30, 20]) == [500_000_000, 300_000_000, 200_000_000]


def test_receipt_hash_stable_and_sensitive():
    r = Receipt(PAYER, (ALICE, BOB), (5, 5), "lunch", "n1")
    assert r.memo_hash_hex() == Receipt(PAYER, (ALICE, BOB), (5, 5), "lunch", "n1").memo_hash_hex()
    assert r.memo_hash_hex() != Receipt(PAYER, (ALICE, BOB), (5, 6), "lunch", "n1").memo_hash_hex()
    assert r.memo_hash_hex() != Receipt(PAYER, (BOB, ALICE), (5, 5), "lunch", "n1").memo_hash_hex()
    assert len(bytes.fromhex(r.memo_hash_hex())) == 32  # fits Stellar memo hash


def test_receipt_validation_rejects_bad_inputs():
    bad = [
        lambda: Receipt("GAAA", (ALICE,), (5,), "x", "n"),          # bad key format
        lambda: Receipt(PAYER, (ALICE, ALICE), (5, 5), "x", "n"),  # duplicate payee
        lambda: Receipt(PAYER, (ALICE,), (0,), "x", "n"),          # zero amount
        lambda: Receipt(PAYER, (ALICE, BOB), (5,), "x", "n"),      # length mismatch
        lambda: Receipt(PAYER, (), (), "x", "n"),                   # no payees
        lambda: Receipt(PAYER, (ALICE,), (5,), "", "n"),           # empty purpose
        lambda: plan_split(PAYER, [ALICE, BOB, CAROL], [1, 1, 1], "0.0000002", "x", "n"),
    ]
    for make in bad:
        try:
            make(); raise AssertionError(make)
        except ValueError:
            pass


def test_receipt_json_roundtrip_and_tamper_detection():
    r = plan_split(PAYER, [ALICE, BOB, CAROL], [1, 1, 1], "10.0000001", "payout", "n1")
    assert Receipt.from_json(r.to_json()) == r
    tampered = r.to_json().replace("33333334", "33333335", 1)
    try:
        Receipt.from_json(tampered); raise AssertionError("tamper accepted")
    except ValueError:
        pass


def test_verify_against_horizon_match_and_mismatches():
    r = plan_split(PAYER, [ALICE, BOB], [3, 1], "10", "payout", "n1")
    tx = {"successful": True, "source_account": PAYER, "memo_type": "hash",
          "memo": base64.b64encode(bytes.fromhex(r.memo_hash_hex())).decode()}
    ops = [{"type": "payment", "to": ALICE, "amount": "7.5000000"},
           {"type": "payment", "to": BOB, "amount": "2.5000000"}]
    assert verify_against_horizon(r, tx, ops) == []
    # one stroop skimmed -> mismatch
    skim = [dict(ops[0], amount="7.4999999"), ops[1]]
    assert verify_against_horizon(r, tx, skim)
    # edited invoice (different receipt) -> memo mismatch
    other = plan_split(PAYER, [ALICE, BOB], [1, 1], "10", "payout", "n1")
    assert verify_against_horizon(other, tx, ops)
    # wrong source / failed tx
    assert verify_against_horizon(r, dict(tx, source_account=ALICE), ops)
    assert verify_against_horizon(r, dict(tx, successful=False), ops)


def test_budget_guard():
    g = BudgetGuard(100)
    g.authorize(60); g.authorize(40)
    for amount in (1, 0, -5):
        try:
            g.authorize(amount); raise AssertionError(amount)
        except (PermissionError, ValueError):
            pass
    assert g.spent == 100  # failed authorizations never consume budget
