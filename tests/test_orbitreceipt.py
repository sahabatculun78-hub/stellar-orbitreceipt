import random
import sys

sys.path.insert(0, "src")
from orbitreceipt import BudgetGuard, Receipt, split_exact, stroops_to_xlm, xlm_to_stroops


def test_parse_exact():
    assert xlm_to_stroops("10.0000001") == 100_000_001
    assert xlm_to_stroops("0.0000001") == 1
    assert stroops_to_xlm(100_000_001) == "10.0000001"
    for bad in ["1.00000001", "-1", "1e3", "", "1.2.3"]:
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


def test_receipt_hash_stable_and_sensitive():
    r = Receipt("GAAA", ("GBBB", "GCCC"), (5, 5), "lunch", "n1")
    assert r.memo_hash_hex() == Receipt("GAAA", ("GBBB", "GCCC"), (5, 5), "lunch", "n1").memo_hash_hex()
    assert r.memo_hash_hex() != Receipt("GAAA", ("GBBB", "GCCC"), (5, 6), "lunch", "n1").memo_hash_hex()
    assert len(bytes.fromhex(r.memo_hash_hex())) == 32  # fits Stellar memo hash


def test_budget_guard():
    g = BudgetGuard(100)
    g.authorize(60); g.authorize(40)
    try:
        g.authorize(1); raise AssertionError("over budget allowed")
    except PermissionError:
        pass
