"""Purchase history models."""

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class PurchaseHistoryEntry:
    """A single purchase history entry."""

    date: datetime | None = None
    store_name: str = ""
    store_ledger: str = ""
    total_amount: float = 0.0
    points_earned: int = 0
    bonus_earned: float = 0.0
    items: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PurchaseHistoryEntry":
        # Parse date from various formats
        date = None
        date_str = (
            data.get("date")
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
            store_name=str(data.get("storeName") or data.get("store") or ""),
            store_ledger=str(data.get("storeLedgerAccountNumber") or data.get("ledgerAccountNumber") or ""),
            total_amount=float(data.get("totalAmount") or data.get("amount") or 0.0),
            points_earned=int(data.get("pointsEarned") or data.get("points") or 0),
            bonus_earned=float(data.get("bonusEarned") or data.get("bonus") or 0.0),
            items=data.get("items") or data.get("products") or [],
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
