"""OrbitReceipt: exact split payments + verifiable receipts on Stellar.

Money is handled in integer stroops (1 XLM = 10_000_000 stroops) so splits
never lose or invent value to float rounding. A receipt is a canonical JSON
document whose SHA-256 goes into the Stellar memo hash, letting anyone verify
that an on-chain payment matches the off-chain invoice exactly.
"""
import base64
import hashlib
import json
import re
from dataclasses import dataclass

STROOPS_PER_XLM = 10_000_000


def xlm_to_stroops(text: str) -> int:
    """Parse a decimal XLM string exactly (max 7 dp). No floats."""
    if not isinstance(text, str) or not text or text.count(".") > 1:
        raise ValueError(f"bad amount: {text!r}")
    whole, _, frac = text.partition(".")
    if not whole.isdigit() or ("." in text and not frac.isdigit()) or len(frac) > 7:
        raise ValueError(f"bad amount: {text!r}")
    return int(whole) * STROOPS_PER_XLM + int((frac + "0000000")[:7] or 0)


def stroops_to_xlm(stroops: int) -> str:
    sign = "-" if stroops < 0 else ""
    whole, frac = divmod(abs(stroops), STROOPS_PER_XLM)
    return f"{sign}{whole}.{frac:07d}".rstrip("0").rstrip(".") or "0"


def split_exact(total_stroops: int, weights: list[int]) -> list[int]:
    """Largest-remainder split: parts sum to total exactly, deterministically."""
    if total_stroops < 0 or not weights or any(w <= 0 for w in weights):
        raise ValueError("total must be >= 0 and weights positive")
    wsum = sum(weights)
    parts = [total_stroops * w // wsum for w in weights]
    remainders = sorted(range(len(weights)),
                        key=lambda i: (-(total_stroops * weights[i] % wsum), i))
    for i in remainders[: total_stroops - sum(parts)]:
        parts[i] += 1
    assert sum(parts) == total_stroops
    return parts


@dataclass(frozen=True)
class Receipt:
    payer: str
    payees: tuple[str, ...]
    amounts_stroops: tuple[int, ...]
    purpose: str
    nonce: str

    def canonical(self) -> bytes:
        doc = {"v": 1, "payer": self.payer, "payees": list(self.payees),
               "amounts_stroops": list(self.amounts_stroops),
               "purpose": self.purpose, "nonce": self.nonce}
        return json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()

    def __post_init__(self):
        for addr in (self.payer, *self.payees):
            if not re.fullmatch(r"G[A-Z2-7]{55}", addr or ""):
                raise ValueError(f"bad Stellar public key: {addr!r}")
        if not self.payees or len(self.payees) != len(self.amounts_stroops):
            raise ValueError("payees and amounts must be non-empty and equal length")
        if len(set(self.payees)) != len(self.payees):
            raise ValueError("duplicate payee")
        if any(not isinstance(a, int) or a <= 0 for a in self.amounts_stroops):
            raise ValueError("amounts must be positive integer stroops")
        if not self.purpose or len(self.purpose) > 128:
            raise ValueError("purpose must be 1..128 chars")
        if not self.nonce or len(self.nonce) > 64:
            raise ValueError("nonce must be 1..64 chars")

    @property
    def total_stroops(self) -> int:
        return sum(self.amounts_stroops)

    def memo_hash_hex(self) -> str:
        return hashlib.sha256(self.canonical()).hexdigest()

    def to_json(self) -> str:
        return json.dumps({"payer": self.payer, "payees": list(self.payees),
                           "amounts_stroops": list(self.amounts_stroops),
                           "purpose": self.purpose, "nonce": self.nonce,
                           "memo_hash_hex": self.memo_hash_hex()}, indent=2)

    @classmethod
    def from_json(cls, text: str) -> "Receipt":
        d = json.loads(text)
        r = cls(d["payer"], tuple(d["payees"]), tuple(d["amounts_stroops"]),
                d["purpose"], d["nonce"])
        if "memo_hash_hex" in d and d["memo_hash_hex"] != r.memo_hash_hex():
            raise ValueError("memo_hash_hex does not match receipt contents")
        return r


def plan_split(payer: str, payees, weights, total_xlm: str,
               purpose: str, nonce: str) -> Receipt:
    """Plan an exact weighted split and return its verifiable receipt."""
    parts = split_exact(xlm_to_stroops(total_xlm), list(weights))
    if any(p == 0 for p in parts):
        raise ValueError("split would pay 0 stroops to a payee; raise total or drop payee")
    return Receipt(payer, tuple(payees), tuple(parts), purpose, nonce)


def verify_against_horizon(receipt: Receipt, tx: dict, operations: list) -> list[str]:
    """Pure check of a Horizon tx + its operations against a receipt.

    Returns a list of mismatches; empty means the on-chain payment matches
    the off-chain receipt exactly (source, memo hash, every payee/amount).
    """
    errors = []
    if not tx.get("successful"):
        errors.append("transaction not successful")
    if tx.get("source_account") != receipt.payer:
        errors.append(f"source {tx.get('source_account')} != payer {receipt.payer}")
    if tx.get("memo_type") != "hash":
        errors.append(f"memo_type {tx.get('memo_type')!r} != 'hash'")
    else:
        try:
            memo_hex = base64.b64decode(tx.get("memo", "")).hex()
        except Exception:
            memo_hex = ""
        if memo_hex != receipt.memo_hash_hex():
            errors.append("memo hash does not match receipt")
    payments = [(op.get("to"), xlm_to_stroops(op["amount"]))
                for op in operations if op.get("type") == "payment"]
    expected = list(zip(receipt.payees, receipt.amounts_stroops))
    if payments != expected:
        errors.append(f"payments {payments} != receipt {expected}")
    return errors


class BudgetGuard:
    """Per-agent spending cap, checked before any payment is signed."""

    def __init__(self, cap_stroops: int):
        if cap_stroops <= 0:
            raise ValueError("cap must be positive")
        self.cap = cap_stroops
        self.spent = 0

    def authorize(self, amount_stroops: int) -> None:
        if amount_stroops <= 0:
            raise ValueError("amount must be positive")
        if self.spent + amount_stroops > self.cap:
            raise PermissionError(
                f"budget exceeded: spent {self.spent} + {amount_stroops} > cap {self.cap} stroops")
        self.spent += amount_stroops
