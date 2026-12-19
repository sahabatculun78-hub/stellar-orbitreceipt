# OrbitReceipt

Exact split payments with verifiable receipts on Stellar — built for
**Stellar Hacks: Full Orbit** (DoraHacks, $10,000 pool, top 10 paid in XLM,
deadline 29 Dec 2026 20:00 UTC).

## Problem
Splitting a payment (team payouts, agent revenue shares, group bills) with
floats silently loses or invents stroops, and an off-chain invoice can be
edited after the on-chain payment lands. Nobody can prove the two match.

## What it does
- **Exact money math**: amounts parsed to integer stroops (no floats, max
  7 dp); largest-remainder splits always sum to the total exactly and are
  deterministic (fuzz-tested over 20,000 random cases).
- **Verifiable receipt**: the canonical JSON receipt (payer, payees, exact
  stroop amounts, purpose, nonce) is SHA-256 hashed into the Stellar
  **memo hash**, so anyone can re-derive and compare against Horizon.
- **Agent budget guard**: a hard spending cap checked before signing —
  an autonomous agent can never pay past its authorized budget.
- **One transaction, many payees**: the demo funds testnet accounts via
  Friendbot and pays a 3-way split of an awkward amount (10.0000001 XLM)
  in a single transaction, then independently verifies the memo on Horizon.

## How to run
```bash
python3 -m venv .venv
.venv/bin/pip install stellar-sdk pytest
.venv/bin/python -m pytest -q        # 4 tests incl. 20k-case split fuzz
.venv/bin/python demo_testnet.py     # testnet only; prints tx hash + VERIFIED
```
No secrets or environment variables needed. Demo keys are generated fresh,
used once on testnet, and never printed.

## Status (honest)
Core library + tests complete and passing (4 tests, 20k-case fuzz).
Demo verified up to Friendbot funding + signed envelope on testnet.
On 2026-12-19 three submit attempts timed out at the Horizon POST from
this environment (even an invalid-tx POST hangs; Horizon GET is fast);
each precomputed tx hash was checked on Horizon afterwards and confirmed
NOT landed (404), so no duplicate payment exists. Re-running
`demo_testnet.py` from a network where Horizon POST works captures the
tx hash + VERIFIED line for judges.
