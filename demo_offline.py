"""Offline 10-second demo (no network, no keys): exact split + receipt hash."""
import sys
sys.path.insert(0, "src")
from orbitreceipt import BudgetGuard, plan_split, stroops_to_xlm, xlm_to_stroops

# Real-format testnet addresses (public keys only, no secrets).
PAYER = "GD3C77UXKJOQB2DWJKWYWJHNP4BXZLJFUWGSFXXFRHQ2W6GGRYVOYJPE"
PAYEES = ["GAVNWVGHKTJAOQBAI27E5WO5MI2MPZVDLUGIVH737LEDGM63VM3IWZX4",
          "GDIRX7BGTKGNQB63L4SDEGAFOPWDYTDN3ZS2TWOONVAOACDGE3BEA3GN",
          "GB3UJT52GCLHUWIRZX6OJBD3GSIGLYFRYZYIXKE3BYHDX23APGZU6FP5"]

for total, weights in [("10.0000001", [1, 1, 1]), ("100", [50, 30, 20]),
                       ("0.0000010", [1, 1, 1])]:
    r = plan_split(PAYER, PAYEES, weights, total, "team payout", "demo-nonce-1")
    parts = [stroops_to_xlm(a) for a in r.amounts_stroops]
    print(f"{total} XLM weights {weights} -> {parts} "
          f"(sum {stroops_to_xlm(r.total_stroops)}, exact)")
    print(f"  receipt memo hash: {r.memo_hash_hex()}")

guard = BudgetGuard(cap_stroops=xlm_to_stroops("25"))
guard.authorize(xlm_to_stroops("10.0000001"))
try:
    guard.authorize(xlm_to_stroops("20"))
except PermissionError as e:
    print(f"budget guard blocked over-cap payment: {e}")
