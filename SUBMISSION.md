# DoraHacks submission draft — Stellar Hacks: Full Orbit

**Project:** OrbitReceipt
**Tagline:** Exact split payments with verifiable receipts on Stellar.

**Description:** Splitting a payment with floats silently loses or invents
stroops, and an off-chain invoice can be edited after the on-chain payment
lands. OrbitReceipt parses amounts to integer stroops (no floats, max 7 dp),
splits with the largest-remainder method so parts always sum to the total
exactly (fuzz-tested over 20,000 cases), hashes the canonical JSON receipt
(SHA-256) into the Stellar memo hash so anyone can re-derive it and compare
against Horizon, and enforces a hard per-agent budget cap before signing.
The demo funds testnet accounts via Friendbot and pays a 3-way split of
10.0000001 XLM in one transaction, then independently verifies the memo and
every payment amount on Horizon. Before submitting it persists the public
state and precomputed tx hash, so a submit timeout is resolved by querying
Horizon for that hash — never by blindly re-paying.

**Repo:** https://github.com/sahabatculun78-hub/stellar-orbitreceipt (to push)
**Tests:** 4 passing incl. 20k-case split fuzz (`.venv/bin/python -m pytest -q`)
**Demo:** `.venv/bin/python demo_testnet.py` (testnet only, $0)
