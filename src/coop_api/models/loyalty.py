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
            points=int(_f(data.get("points"))),
            monetary=_f(data.get("monetary")),
            type=data.get("type", ""),
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    # Alias for compatibility with Pydantic-style model_dump
    model_dump = to_dict


def _f(value: Any, default: float = 0.0) -> float:
    """Tolerant float parse (comma decimals / space-grouped strings)."""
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
class BonusLevel:
    """A level in the bonus ladder.

    Live upstream shape (verified 2026-12-28): ``{fromAmount, toAmount,
    reward, current, completed, order, rewardLabel, amountCompleted,
    amountRemaining}`` — no id/label/amountRequired/percentage. Those
    legacy keys are still accepted when present.
    """

    id: int | str | None = None
    label: str = ""
    current: bool = False
    amount_required: float = 0.0
    amount_remaining: float = 0.0
    percentage: float = 0.0
    monetary_earnings: float = 0.0
    amount_to: float = 0.0
    amount_completed: float = 0.0
    reward: float = 0.0
    completed: bool = False
    order: int | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BonusLevel":
        amount_to = _f(data.get("toAmount", data.get("amountTo")))
        amount_completed = _f(data.get("amountCompleted"))
        percentage = data.get("percentage")
        if percentage is None and amount_to > 0:
            percentage = amount_completed / amount_to * 100.0
        reward = _f(data.get("reward"))
        order = data.get("order")
        return cls(
            id=data.get("id") if data.get("id") is not None else order,
            label=str(data.get("label") or data.get("rewardLabel") or (str(int(reward)) if reward else "")),
            current=bool(data.get("current", False)),
            amount_required=_f(data.get("fromAmount", data.get("amountRequired"))),
            amount_remaining=_f(data.get("amountRemaining")),
            percentage=_f(percentage),
            monetary_earnings=_f(data.get("monetaryEarnings")),
            amount_to=amount_to,
            amount_completed=amount_completed,
            reward=reward,
            completed=bool(data.get("completed", False)),
            order=int(order) if isinstance(order, (int, float)) and not isinstance(order, bool) else None,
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
            total_points=int(_f(data.get("points", data.get("totalPoints")))),
            total_monetary=_f(data.get("monetaryWorth", data.get("monetaryEarnings"))),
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
