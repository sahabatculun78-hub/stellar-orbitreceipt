# OrbitReceipt

**Exact split payments with verifiable receipts on Stellar.**
Built for **Stellar Hacks: Full Orbit** (DoraHacks, $10,000 pool, top 10 paid
in XLM, deadline 29 Dec 2026 20:00 UTC).

## Live testnet proof (verify it yourself, 30 seconds)

| | |
|---|---|
| Tx hash | `f90928c632fee34f30f83501735167ec37e50cd99f35e1853e532e037624162d` |
| Ledger | 6333428 (Stellar testnet, successful) |
| Explorer | https://stellar.expert/explorer/testnet/tx/f90928c632fee34f30f83501735167ec37e50cd99f35e1853e532e037624162d |
| Split | 10.0000001 XLM → 3.3333334 + 3.3333334 + 3.3333333 (exact, 1 tx, 3 payment ops) |
| Receipt memo hash | `1d1794f3cbaf6edb60405a2b75b25b3f1120d6212c6035dc0a0e5d7accd8692c` |

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python verify_receipt.py --state demo_state.json   # -> VERIFIED
```

`verify_receipt.py` trusts nothing in this repo: it re-derives the SHA-256 of
the canonical receipt in `receipt.json`, fetches the transaction and its
operations from Horizon, and checks source account, memo hash, and every
payee/amount to the stroop. Edit one stroop in `receipt.json` and it fails.

## Problem

Splitting a payment (team payouts, agent revenue shares, group bills) with
floats silently loses or invents stroops, and an off-chain invoice can be
edited after the on-chain payment lands. Nobody can prove the two match —
and an autonomous agent with a wallet can overspend its mandate.

## What it does

- **Exact money math** — amounts parsed to integer stroops (no floats, max
  7 dp, strict format); largest-remainder splits always sum to the total
  exactly and deterministically (fuzz-tested over 20,000 random cases,
  each part within 1 stroop of fair).
- **Verifiable receipt** — canonical JSON receipt (payer, payees, exact
  stroop amounts, purpose, nonce) is SHA-256 hashed into the Stellar
  **memo hash**. Anyone can re-derive it and compare against Horizon;
  a tampered invoice or a skimmed stroop fails verification.
- **Receipt validation** — bad key format, duplicate payees, zero amounts,
  length mismatches, and zero-stroop split parts are rejected before signing.
- **Agent budget guard** — a hard spending cap checked before signing;
  failed authorizations never consume budget, so an agent cannot pay past
  its authorized mandate.
- **Idempotent submit** — the demo persists public state + the precomputed
  tx hash *before* submitting. On any transport timeout it polls Horizon
  for that exact hash instead of blindly re-paying; a definitive Horizon
  rejection is surfaced, never retried as a second payment.

## Judge quickstart

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest -q              # 8 tests incl. 20k-case split fuzz
.venv/bin/python demo_offline.py           # 10s, no network: splits + guard
.venv/bin/python verify_receipt.py --state demo_state.json   # verify live tx
.venv/bin/python demo_testnet.py           # fresh testnet run (Friendbot, $0)
```

No secrets or environment variables needed. Demo keys are generated fresh,
used once on testnet, and never printed or stored.

## Layout

- `src/orbitreceipt.py` — core library (stdlib only): parsing, exact splits,
  `Receipt` + validation, `plan_split`, `verify_against_horizon`, `BudgetGuard`
- `demo_testnet.py` — Friendbot → 1 tx, 3-way exact split → Horizon verify
- `verify_receipt.py` — standalone receipt-vs-Horizon verifier CLI
- `demo_offline.py` — offline demo for judges without network
- `tests/test_orbitreceipt.py` — 8 tests; CI in `.github/workflows/ci.yml`
- `demo_state.json` / `receipt.json` / `DEMO_OUTPUT.txt` — proof artifacts

## Who it's for

Teams and AI agents paying revenue shares, bounties, or group bills on
Stellar who need the invoice and the on-chain payment to be provably the
same thing — plus a hard budget cap an agent cannot exceed.

## Limitations (honest)

Native XLM payments only (no issued assets / trustlines yet); receipt
privacy is hash-only by design (contents stay off-chain); testnet proof,
not audited, not for mainnet funds without review. Earlier submit timeouts
(2026-12-19) were traced to `urllib` ignoring proxy env vars in this
sandbox while `requests` honours them; the demo now uses `requests` and
the tx above landed and verified.
