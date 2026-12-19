# DoraHacks submission — Stellar Hacks: Full Orbit

**Project:** OrbitReceipt
**Tagline:** Exact split payments with verifiable receipts on Stellar.
**Repo:** https://github.com/sahabatculun78-hub/stellar-orbitreceipt
**Testnet tx:** f90928c632fee34f30f83501735167ec37e50cd99f35e1853e532e037624162d
(ledger 6333428, successful) —
https://stellar.expert/explorer/testnet/tx/f90928c632fee34f30f83501735167ec37e50cd99f35e1853e532e037624162d

**Description:** Splitting a payment with floats silently loses or invents
stroops, and an off-chain invoice can be edited after the on-chain payment
lands. OrbitReceipt parses amounts to integer stroops (no floats, max 7 dp),
splits with the largest-remainder method so parts always sum to the total
exactly (fuzz-tested over 20,000 cases), validates receipts (duplicate
payees, zero amounts, bad keys rejected pre-signing), hashes the canonical
JSON receipt (SHA-256) into the Stellar memo hash so anyone can re-derive
it and compare against Horizon, and enforces a hard per-agent budget cap
before signing. The demo funds testnet accounts via Friendbot and pays a
3-way split of 10.0000001 XLM in one transaction; `verify_receipt.py` then
independently re-checks source, memo hash, and every payment amount against
Horizon. Before submitting, the demo persists public state and the
precomputed tx hash, so a submit timeout is resolved by querying Horizon
for that hash — never by blindly re-paying.

**Verify in 30s:** `pip install -r requirements.txt && python verify_receipt.py --state demo_state.json` → VERIFIED
**Tests:** 8 passing incl. 20k-case split fuzz (`python -m pytest -q`), CI included
**Demo:** `python demo_offline.py` (offline) or `python demo_testnet.py` (testnet, $0)
