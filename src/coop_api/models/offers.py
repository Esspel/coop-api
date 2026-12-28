"""Offers and deals models."""

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class PersonalOffer:
    """A personal targeted offer for a member."""

    identifier: str = ""
    title: str = ""
    description: str = ""
    status: int | str | None = None
    offer_data: dict[str, Any] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)
    # offerType in POST /{listId}/offer/{offerType}:{offerId}; personal offers
    # use "ADOBE" keyed by the numeric offer id (verified live 2026-12-28:
    # app-created list rows carry offerType ADOBE + offerIdentifier =
    # offer.id; the hex activation identifier with type "GKE" creates rows
    # the Coop app does not count). Store deals use "DKE" (see Deal).
    offer_type: str = "ADOBE"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PersonalOffer":
        offer_obj = data.get("offer") or data
        return cls(
            identifier=str(
                data.get("identifier")
                or offer_obj.get("identifier")
                or data.get("id")
                or ""
            ),
            title=str(offer_obj.get("title") or offer_obj.get("name") or ""),
            description=str(offer_obj.get("description") or offer_obj.get("Display") or ""),
            status=data.get("status"),
            offer_data=offer_obj if isinstance(offer_obj, dict) else {},
            raw=data,
            offer_type=str(
                data.get("offerType") or offer_obj.get("offerType") or "ADOBE"
            ),
        )

    @property
    def is_active(self) -> bool:
        """Check if the offer is in an active state."""
        return self.status in (1, "1", 3, "3", "Active", "active", None)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    model_dump = to_dict


@dataclass
class Deal:
    """A store deal or offer."""

    id: str = ""
    title: str = ""
    brand: str = ""
    description: str = ""
    price: str = ""
    is_member_price: bool = False
    comparative_price: str = ""
    image_url: str = ""
    external_id: str = ""
    campaign_id: str = ""
    raw: dict[str, Any] = field(default_factory=dict)
    # Store deals come from the dke/offers API domain; their shopping-list
    # offerType is "DKE" (personal offers use "GKE").
    offer_type: str = "DKE"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Deal":
        content = data.get("content") or {}
        price_info = data.get("priceInformation") or {}
        splash = price_info.get("unifiedSplash") or {}

        val = splash.get("value", "")
        unit = splash.get("unit", "")
        tag = splash.get("tag", "")
        price_display = (
            f"{val} {unit} {tag}".strip()
            if val
            else str(price_info.get("price") or price_info.get("discountValue") or "")
        )

        return cls(
            id=str(data.get("id") or ""),
            title=str(
                data.get("heading")
                or data.get("title")
                or data.get("name")
                or content.get("title")
                or ""
            ),
            brand=str(content.get("brand") or ""),
            description=str(content.get("description") or ""),
            price=price_display,
            is_member_price=bool(price_info.get("isMemberPrice")),
            comparative_price=str(
                price_info.get("comparativePriceText")
                or price_info.get("enrichedComparisonPrice")
                or content.get("comparativePriceText")
                or ""
            ),
            image_url=str(
                data.get("imageUrl")
                or content.get("imageUrl")
                or data.get("image")
                or ""
            ),
            external_id=str(data.get("externalId") or content.get("externalId") or ""),
            campaign_id=str(data.get("campaignId") or data.get("id") or ""),
            raw=data,
            offer_type=str(data.get("offerType") or content.get("offerType") or "DKE"),
        )

    @property
    def articles(self) -> list[dict[str, Any]]:
        """Extract article details from cluster items."""
        articles = []
        for item in self.raw.get("clusterInteriorOffers") or self.raw.get("clusterItems") or []:
            if isinstance(item, dict):
                item_content = item.get("content") or {}
                vol_parts = []
                if item_content.get("weightVolume") or item.get("netVolume"):
                    vol_parts.append(str(item_content.get("weightVolume") or item.get("netVolume")))
                if item_content.get("netContentUnit"):
                    vol_parts.append(str(item_content.get("netContentUnit")))
                articles.append(
                    {
                        "ean": item.get("externalId") or item_content.get("externalId"),
                        "volume": " ".join(vol_parts).strip(),
                        "campaign_id": item.get("campaignId") or item.get("id"),
                        "image_url": item_content.get("imageUrl") or item.get("image"),
                        "title": item_content.get("title") or item.get("title"),
                        "amount_information": item_content.get("amountInformation"),
                        "brand": item_content.get("brand"),
                    }
                )
        return articles

    def to_dict(self) -> dict[str, Any]:
        """Convert to dict for backwards compatibility."""
        return asdict(self)

    model_dump = to_dict


@dataclass
class SortingGroup:
    """A group of offers/deals for a store."""

    id: str = ""
    name: str = ""
    deals: list[Deal] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SortingGroup":
        deals = []
        for c in data.get("campaigns") or data.get("offers") or data.get("items") or [data]:
            if isinstance(c, dict):
                deals.append(Deal.from_dict(c))
        return cls(
            id=str(data.get("id") or ""),
            name=str(data.get("name") or data.get("title") or ""),
            deals=deals,
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    model_dump = to_dict


@dataclass
class StoreOffer:
    """Aggregated store offers."""

    sorting_groups: list[SortingGroup] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StoreOffer":
        if isinstance(data, list):
            groups = [SortingGroup.from_dict(g) for g in data if isinstance(g, dict)]
        else:
            groups = [
                SortingGroup.from_dict(g)
                for g in data.get("sortingGroups") or data.get("offers") or data.get("items") or []
                if isinstance(g, dict)
            ]
        return cls(sorting_groups=groups, raw=data)

    @property
    def all_deals(self) -> list[Deal]:
        """Return all deals from all sorting groups."""
        deals = []
        for group in self.sorting_groups:
            deals.extend(group.deals)
        return deals

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    model_dump = to_dict
