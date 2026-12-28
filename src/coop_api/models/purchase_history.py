"""Purchase history models."""

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any


def _num(value: Any, default: float = 0.0) -> float:
    """Tolerant numeric parse (Swedish comma/space strings, None)."""
    if isinstance(value, bool):
        return default
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str) and value.strip():
        try:
            return float(value.strip().replace("\xa0", "").replace(" ", "").replace(",", "."))
        except ValueError:
            return default
    return default


@dataclass
class PurchaseHistoryEntry:
    """A single purchase history entry.

    Live upstream shape (verified 2026-12-28): purchases are transactions
    ``{timestamp, description (store name), descriptionDetails,
    transactionType, transactionTypeId, monetaryValue, id, old}`` — there
    is no per-purchase item list, store ledger, points or bonus field.
    Older/guessed key variants are still accepted for compatibility.
    """

    date: datetime | None = None
    store_name: str = ""
    store_ledger: str = ""
    total_amount: float = 0.0
    points_earned: int = 0
    bonus_earned: float = 0.0
    items: list[dict[str, Any]] = field(default_factory=list)
    transaction_type: str = ""
    transaction_type_id: Any = None
    description_details: str = ""
    purchase_id: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PurchaseHistoryEntry":
        # Parse date from various formats (live key: timestamp)
        date = None
        date_str = (
            data.get("timestamp")
            or data.get("date")
            or data.get("purchaseDate")
            or data.get("created")
            or data.get("time")
        )
        if date_str:
            for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
                try:
                    date = datetime.strptime(str(date_str)[:19], fmt)
                    break
                except ValueError:
                    continue

        return cls(
            date=date,
            store_name=str(data.get("description") or data.get("storeName") or data.get("store") or ""),
            store_ledger=str(data.get("storeLedgerAccountNumber") or data.get("ledgerAccountNumber") or ""),
            total_amount=_num(data.get("monetaryValue", data.get("totalAmount", data.get("amount")))),
            points_earned=int(_num(data.get("pointsEarned", data.get("points")))),
            bonus_earned=_num(data.get("bonusEarned", data.get("bonus"))),
            items=data.get("items") or data.get("products") or [],
            transaction_type=str(data.get("transactionType") or ""),
            transaction_type_id=data.get("transactionTypeId"),
            description_details=str(data.get("descriptionDetails") or ""),
            purchase_id=str(data.get("id") or ""),
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    model_dump = to_dict


@dataclass
class PurchaseHistory:
    """Monthly purchase history."""

    year: int = 0
    month: int = 0
    entries: list[PurchaseHistoryEntry] = field(default_factory=list)
    raw: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_list(cls, data: list[dict[str, Any]], year: int, month: int) -> "PurchaseHistory":
        entries = []
        for item in data:
            if isinstance(item, dict):
                entries.append(PurchaseHistoryEntry.from_dict(item))
        return cls(year=year, month=month, entries=entries, raw=data)

    @property
    def total_spent(self) -> float:
        return sum(e.total_amount for e in self.entries)

    @property
    def total_points(self) -> int:
        return sum(e.points_earned for e in self.entries)

    @property
    def total_bonus(self) -> float:
        return sum(e.bonus_earned for e in self.entries)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    model_dump = to_dict
