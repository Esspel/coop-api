"""Loyalty and bonus models."""

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class PointGrouping:
    """A grouping of bonus points (e.g., monthly bonus, member prices)."""

    id: int | str | None = None
    label: str = ""
    points: int = 0
    monetary: float = 0.0
    type: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PointGrouping":
        return cls(
            id=data.get("id"),
            label=data.get("label", ""),
            points=data.get("points", 0),
            monetary=float(data.get("monetary", 0.0)),
            type=data.get("type", ""),
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    # Alias for compatibility with Pydantic-style model_dump
    model_dump = to_dict


@dataclass
class BonusLevel:
    """A level in the bonus ladder."""

    id: int | str | None = None
    label: str = ""
    current: bool = False
    amount_required: float = 0.0
    amount_remaining: float = 0.0
    percentage: float = 0.0
    monetary_earnings: float = 0.0

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BonusLevel":
        return cls(
            id=data.get("id"),
            label=data.get("label", ""),
            current=data.get("current", False),
            amount_required=float(data.get("amountRequired", 0.0)),
            amount_remaining=float(data.get("amountRemaining", 0.0)),
            percentage=float(data.get("percentage", 0.0)),
            monetary_earnings=float(data.get("monetaryEarnings", 0.0)),
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    model_dump = to_dict


@dataclass
class LoyaltyBalance:
    """Loyalty points balance response."""

    member_id: str = ""
    member_number: str = ""
    total_points: int = 0
    total_monetary: float = 0.0
    account_info: dict[str, Any] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LoyaltyBalance":
        account = data.get("accountInfo") or data.get("profile") or data
        return cls(
            member_id=str(
                account.get("memberId")
                or account.get("memberNumber")
                or account.get("cardId")
                or account.get("id")
                or data.get("memberId")
                or data.get("memberNumber")
                or ""
            ),
            member_number=str(account.get("memberNumber") or data.get("memberNumber") or ""),
            total_points=int(data.get("points", 0)),
            total_monetary=float(data.get("monetaryEarnings", 0.0)),
            account_info=account if isinstance(account, dict) else {},
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    model_dump = to_dict


@dataclass
class LoyaltySummary:
    """Yearly loyalty summary."""

    monetary_earnings: float = 0.0
    point_groupings: list[PointGrouping] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LoyaltySummary":
        groupings = []
        for g in data.get("pointGroupings") or []:
            if isinstance(g, dict):
                groupings.append(PointGrouping.from_dict(g))
        return cls(
            monetary_earnings=float(data.get("monetaryEarnings", 0.0)),
            point_groupings=groupings,
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    model_dump = to_dict


@dataclass
class LoyaltyTimeline:
    """Monthly bonus timeline and loyalty ladder progress."""

    bonus_progress_monetary: str = ""
    bonus_progress_points: str = ""
    levels: list[BonusLevel] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LoyaltyTimeline":
        levels = []
        for lvl in data.get("levels") or []:
            if isinstance(lvl, dict):
                levels.append(BonusLevel.from_dict(lvl))
        return cls(
            bonus_progress_monetary=str(data.get("bonusProgressMonetary", "")),
            bonus_progress_points=str(data.get("bonusProgressPoints", "")),
            levels=levels,
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    model_dump = to_dict
