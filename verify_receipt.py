"""Independently verify a receipt against Horizon. Judges: no trust needed.

Usage:
  .venv/bin/python verify_receipt.py --state demo_state.json
  .venv/bin/python verify_receipt.py --tx <hash> --receipt receipt.json
Exit 0 + VERIFIED only if source, memo hash and every payment match exactly.
"""
import argparse, json, sys
sys.path.insert(0, "src")
import requests
from orbitreceipt import Receipt, verify_against_horizon

HORIZON = "https://horizon-testnet.stellar.org"

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tx"); ap.add_argument("--receipt", default="receipt.json")
    ap.add_argument("--state")
    a = ap.parse_args()
    tx_hash = a.tx
    if a.state:
        tx_hash = json.load(open(a.state))["tx_hash"]
    if not tx_hash:
        ap.error("--tx or --state required")
    receipt = Receipt.from_json(open(a.receipt).read())
    tx = requests.get(f"{HORIZON}/transactions/{tx_hash}", timeout=30)
    if tx.status_code == 404:
        print(f"NOT FOUND on Horizon testnet: {tx_hash}"); return 1
    tx.raise_for_status()
    ops = requests.get(f"{HORIZON}/transactions/{tx_hash}/operations",
                       params={"limit": 200}, timeout=30)
    ops.raise_for_status()
    errors = verify_against_horizon(
        receipt, tx.json(), ops.json()["_embedded"]["records"])
    if errors:
        print("MISMATCH:"); [print(" -", e) for e in errors]; return 1
    print(f"VERIFIED tx {tx_hash} ledger {tx.json()['ledger']}")
    print(f"memo hash {receipt.memo_hash_hex()} matches receipt; "
          f"{len(receipt.payees)} payments sum to {receipt.total_stroops} stroops")
    print(f"https://stellar.expert/explorer/testnet/tx/{tx_hash}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
