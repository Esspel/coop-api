"""Store models."""

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Store:
    """Basic store information."""

    id: str = ""
    ledger_account_number: str = ""
    name: str = ""
    address: str = ""
    city: str = ""
    postal_code: str = ""
    latitude: float = 0.0
    longitude: float = 0.0
    distance_km: float | None = None
    concept_name: str = ""
    url: str = ""
    is_main_favorite_store: bool = False
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Store":
        def _f(v: Any) -> float:
            try:
                return float(v or 0.0)
            except (TypeError, ValueError):
                return 0.0

        return cls(
            id=str(data.get("id") or data.get("storeId") or ""),
            ledger_account_number=str(data.get("ledgerAccountNumber") or data.get("reskontranummer") or ""),
            name=str(data.get("name") or ""),
            address=str(data.get("address") or data.get("street") or ""),
            city=str(data.get("city") or data.get("postalCity") or ""),
            postal_code=str(data.get("postalCode") or data.get("zipCode") or ""),
            latitude=_f(data.get("latitude") or data.get("lat")),
            longitude=_f(data.get("longitude") or data.get("lon")),
            distance_km=float(data["distanceKm"]) if data.get("distanceKm") is not None else None,
            concept_name=str(data.get("conceptName") or ""),
            url=str(data.get("url") or ""),
            is_main_favorite_store=bool(data.get("isMainFavoriteStore", False)),
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    model_dump = to_dict


@dataclass
class FavoriteStore(Store):
    """A member's favorite store with additional metadata."""

    is_primary: bool = False


@dataclass
class StoreInfo(Store):
    """Comprehensive store information including services and opening hours."""

    phone: str = ""
    email: str = ""
    services: list[str] = field(default_factory=list)
    amenities: list[str] = field(default_factory=list)
    opening_hours: dict[str, Any] = field(default_factory=dict)
    holiday_hours: list[dict[str, Any]] = field(default_factory=list)
    concept: str = ""
    store_type: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StoreInfo":
        base = Store.from_dict(data)
        return cls(
            id=base.id,
            ledger_account_number=base.ledger_account_number,
            name=base.name,
            address=base.address,
            city=base.city,
            postal_code=base.postal_code,
            latitude=base.latitude,
            longitude=base.longitude,
            distance_km=base.distance_km,
            concept_name=base.concept_name,
            url=base.url,
            is_main_favorite_store=base.is_main_favorite_store,
            phone=str(data.get("phone") or data.get("telephone") or ""),
            email=str(data.get("email") or ""),
            services=data.get("services") or data.get("amenities") or [],
            amenities=data.get("amenities") or [],
            opening_hours=data.get("openingHours") or data.get("openingHoursRegular") or {},
            holiday_hours=data.get("holidayOpeningHours") or data.get("specialOpeningHours") or [],
            concept=str(data.get("concept") or data.get("storeConcept") or ""),
            store_type=str(data.get("type") or data.get("storeType") or ""),
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    model_dump = to_dict
