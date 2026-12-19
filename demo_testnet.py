"""Demo: fund testnet accounts via Friendbot, pay an exact 3-way split in
one transaction with the receipt hash as memo, then verify on Horizon.

Testnet only. Keys are generated fresh, used once, and never printed.
Before submitting, the public state (addresses, receipt, precomputed tx
hash) is written to demo_state.json so a submit timeout can be resolved by
querying Horizon for that exact hash instead of blindly re-submitting.
Run: .venv/bin/python demo_testnet.py
"""
import base64
import json
import sys
import time
import requests

sys.path.insert(0, "src")
from orbitreceipt import BudgetGuard, Receipt, split_exact, stroops_to_xlm, xlm_to_stroops

from stellar_sdk import Asset, Keypair, HashMemo, Network, Server, TransactionBuilder
from stellar_sdk.exceptions import NotFoundError

HORIZON = "https://horizon-testnet.stellar.org"
STATE_FILE = "demo_state.json"


def friendbot(public_key: str) -> None:
    # requests (a stellar-sdk dependency) honours proxy env vars; urllib does
    # not in some sandboxes, which made every POST hang while GETs worked.
    r = requests.get("https://friendbot.stellar.org",
                     params={"addr": public_key}, timeout=60,
                     headers={"User-Agent": "OrbitReceipt/1.0"})
    assert r.status_code == 200, r.status_code


def fetch_tx(server: Server, tx_hash: str):
    try:
        return server.transactions().transaction(tx_hash).call()
    except NotFoundError:
        return None


def submit_or_recover(server: Server, envelope) -> dict:
    """Submit once; on any transport error, poll Horizon by the precomputed
    hash. Never build/sign a second transaction for the same payment."""
    tx_hash = envelope.hash_hex()
    try:
        # Direct POST with a bounded timeout: the SDK client retries a hung
        # submit for minutes, which is exactly the ambiguity we must avoid.
        r = requests.post(f"{HORIZON}/transactions",
                          data={"tx": envelope.to_xdr()}, timeout=30,
                          headers={"User-Agent": "OrbitReceipt/1.0"})
        if r.status_code >= 400:
            # Definitive Horizon rejection (not ambiguity): surface it, and
            # still confirm by hash below that nothing landed.
            raise RuntimeError(f"Horizon rejected tx {tx_hash}: "
                               f"{r.status_code} {r.text[:300]}")
        return r.json()
    except RuntimeError:
        raise
    except Exception as exc:  # timeout / connection reset: tx may have landed
        print(f"submit raised {type(exc).__name__}; polling Horizon for {tx_hash}")
        for _ in range(30):
            found = fetch_tx(server, tx_hash)
            if found is not None:
                return found
            time.sleep(2)
        raise RuntimeError(
            f"tx {tx_hash} not found on Horizon after polling; "
            "check demo_state.json before any retry") from exc


def main() -> None:
    server = Server(HORIZON)
    payer, alice, bob, carol = (Keypair.random() for _ in range(4))
    for kp in (payer, alice, bob, carol):
        friendbot(kp.public_key)
    print("funded 4 testnet accounts via Friendbot")

    total = xlm_to_stroops("10.0000001")          # awkward amount on purpose
    parts = split_exact(total, [1, 1, 1])          # exact, sums to total
    guard = BudgetGuard(cap_stroops=xlm_to_stroops("25"))
    guard.authorize(total)

    receipt = Receipt(payer=payer.public_key,
                      payees=(alice.public_key, bob.public_key, carol.public_key),
                      amounts_stroops=tuple(parts),
                      purpose="OrbitReceipt demo: 3-way exact split",
                      nonce="full-orbit-2026-demo-1")
    account = server.load_account(payer.public_key)
    tx = TransactionBuilder(account, Network.TESTNET_NETWORK_PASSPHRASE, base_fee=100)
    for kp, stroops in zip((alice, bob, carol), parts):
        tx.append_payment_op(kp.public_key, Asset.native(), stroops_to_xlm(stroops))
    tx.add_memo(HashMemo(receipt.memo_hash_hex()))
    envelope = tx.set_timeout(120).build()
    envelope.sign(payer)

    state = {"tx_hash": envelope.hash_hex(),
             "total_xlm": stroops_to_xlm(total),
             "parts_xlm": [stroops_to_xlm(p) for p in parts],
             "receipt_memo_hash": receipt.memo_hash_hex(),
             "payer": payer.public_key,
             "payees": [alice.public_key, bob.public_key, carol.public_key],
             "network": "stellar-testnet"}
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)
    with open("receipt.json", "w") as f:
        f.write(receipt.to_json() + "\n")
    print(f"pre-submit state written to {STATE_FILE}: tx {state['tx_hash']}")

    resp = submit_or_recover(server, envelope)
    assert resp["hash"] == state["tx_hash"]
    state["ledger"] = resp["ledger"]
    state["successful"] = resp.get("successful", True)
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)
    print(json.dumps(state, indent=2))

    # Independent verification: re-read the tx and its operations from Horizon.
    onchain = fetch_tx(server, resp["hash"])
    assert onchain is not None and onchain["successful"]
    assert onchain["memo_type"] == "hash"
    assert base64.b64decode(onchain["memo"]).hex() == receipt.memo_hash_hex()
    ops = server.operations().for_transaction(resp["hash"]).call()["_embedded"]["records"]
    payments = [(op["to"], xlm_to_stroops(op["amount"]))
                for op in ops if op["type"] == "payment"]
    expected = [(kp.public_key, p) for kp, p in zip((alice, bob, carol), parts)]
    assert payments == expected, (payments, expected)
    assert sum(a for _, a in payments) == total
    print("VERIFIED: memo hash + all 3 payment amounts match receipt exactly")
    print(f"https://stellar.expert/explorer/testnet/tx/{resp['hash']}")
    print("Re-verify independently: .venv/bin/python verify_receipt.py --state demo_state.json")


if __name__ == "__main__":
    main()
