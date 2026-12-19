"""OrbitReceipt: exact split payments + verifiable receipts on Stellar.

Money is handled in integer stroops (1 XLM = 10_000_000 stroops) so splits
never lose or invent value to float rounding. A receipt is a canonical JSON
document whose SHA-256 goes into the Stellar memo hash, letting anyone verify
that an on-chain payment matches the off-chain invoice exactly.
"""
import hashlib
import json
from dataclasses import dataclass

STROOPS_PER_XLM = 10_000_000


def xlm_to_stroops(text: str) -> int:
    """Parse a decimal XLM string exactly (max 7 dp). No floats."""
    if not isinstance(text, str) or not text or text.count(".") > 1:
        raise ValueError(f"bad amount: {text!r}")
    whole, _, frac = text.partition(".")
    if not whole.isdigit() or (frac and not frac.isdigit()) or len(frac) > 7:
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

    def memo_hash_hex(self) -> str:
        return hashlib.sha256(self.canonical()).hexdigest()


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
