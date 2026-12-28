"""Utility functions for parsing Coop API responses."""

import re
from typing import Any

from ..config import VALID_UNITS
from ..models import Deal

# Smart svensk ordlista för autokategorisering till Coops avdelningar
PLACEMENT_KEYWORDS = {
    "Mejeri": [
        "mjölk", "ost", "smör", "grädde", "yoghurt", "fil", "keso",
        "creme fraiche", "fetaost", "halloumi", "ägg", "kvarg", "chark"
    ],
    "Frukt och grönt": [
        "banan", "äpple", "tomat", "gurka", "sallad", "lök", "vitlök",
        "potatis", "morot", "paprika", "avokado", "citron", "druvor",
        "chili", "päron", "spenat", "broccoli", "champinjoner"
    ],
    "Bröd": [
        "bröd", "limpa", "fralla", "knäckebröd", "tortilla", "pitabröd",
        "skorpor", "rostbröd", "baguette"
    ],
    "Djupfryst": [
        "pizza", "glass", "ärtor", "pommes", "fryst", "kycklingbitar",
        "fiskpinnar", "flygande jacob"
    ],
    "Konserver · Skafferi": [
        "krossade tomater", "tonfisk", "pasta", "ris", "mjöl", "socker",
        "kaffe", "te", "havregryn", "olja", "kex", "majs", "bönor",
        "ketchup", "senap", "soja", "nudlar", "tacosås"
    ],
    "Kryddor · Smaksättare": [
        "salt", "peppar", "basilika", "oregano", "curry", "buljong",
        "kanel", "paprikapulver", "tackrydda"
    ],
    "Drycker": [
        "läsk", "juice", "vatten", "cola", "fanta", "sprite",
        "energidryck", "cider", "öl"
    ],
    "Städa · Tvätta · Diska": [
        "diskmedel", "tvättmedel", "sköljmedel", "toalettpapper",
        "hushållspapper", "schampo", "tvål", "tandkräm", "deo", "vatten"
    ],
}


def detect_placement(name: str) -> str:
    """Automatically detect Coop placement based on item name keywords."""
    name_lower = name.lower()
    for placement, keywords in PLACEMENT_KEYWORDS.items():
        for kw in keywords:
            if kw in name_lower:
                return placement
    return "Övrigt"


def parse_store_deals(raw_data: Any) -> list[Deal]:
    """Parse deals and sorting groups into structured list of Deal objects."""
    groups = []
    if isinstance(raw_data, list):
        groups = raw_data
    elif isinstance(raw_data, dict):
        groups = (
            raw_data.get("sortingGroups")
            or raw_data.get("offers")
            or raw_data.get("items")
            or []
        )

    deals: list[Deal] = []
    seen_deal_keys: set[str] = set()

    def _build_deal_from_obj(obj: dict[str, Any], parent: dict[str, Any] | None = None) -> Deal | None:
        if not isinstance(obj, dict):
            return None
        parent = parent or {}
        content = obj.get("content") or parent.get("content") or {}
        title = (
            obj.get("heading")
            or obj.get("title")
            or obj.get("name")
            or content.get("title")
            or parent.get("heading")
            or parent.get("title")
            or parent.get("name")
            or (parent.get("content") or {}).get("title")
        )
        if not title:
            return None

        price_info = obj.get("priceInformation") or parent.get("priceInformation") or {}
        splash = price_info.get("unifiedSplash") or {}
        if not splash and isinstance(parent.get("priceInformation"), dict):
            splash = parent.get("priceInformation", {}).get("unifiedSplash") or {}
        val = splash.get("value", "")
        unit = splash.get("unit", "")
        tag = splash.get("tag", "")
        price_display = (
            f"{val} {unit} {tag}".strip()
            if val
            else str(price_info.get("price") or price_info.get("discountValue") or "")
        )

        return Deal(
            id=str(obj.get("id") or parent.get("id") or ""),
            title=str(title),
            brand=str(content.get("brand") or (parent.get("content") or {}).get("brand") or ""),
            description=str(content.get("description") or (parent.get("content") or {}).get("description") or ""),
            price=price_display,
            is_member_price=bool(price_info.get("isMemberPrice")),
            comparative_price=str(
                price_info.get("comparativePriceText")
                or price_info.get("enrichedComparisonPrice")
                or content.get("comparativePriceText")
                or (parent.get("priceInformation") or {}).get("comparativePriceText")
                or ""
            ),
            image_url=str(
                obj.get("imageUrl")
                or content.get("imageUrl")
                or obj.get("image")
                or parent.get("imageUrl")
                or (parent.get("content") or {}).get("imageUrl")
                or parent.get("image")
                or ""
            ),
            external_id=str(obj.get("externalId") or content.get("externalId") or ""),
            campaign_id=str(obj.get("campaignId") or obj.get("id") or ""),
            raw=obj,
            offer_type=str(obj.get("offerType") or content.get("offerType") or "DKE"),
        )

    for g in groups:
        if not isinstance(g, dict):
            continue
        campaigns = g.get("campaigns") or g.get("offers") or g.get("items") or [g]
        for c in campaigns:
            if not isinstance(c, dict):
                continue
            deal = _build_deal_from_obj(c)
            if not deal:
                continue
            cluster_items = c.get("clusterInteriorOffers") or c.get("clusterItems") or []
            articles = []
            for item in cluster_items:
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
            deal.raw["clusterInteriorOffers"] = articles
            # The "Alla" sorting group duplicates every campaign in the
            # per-category groups; count each campaign once (first wins).
            key = deal.campaign_id or deal.id or f"{deal.external_id}|{deal.title}"
            if key in seen_deal_keys:
                continue
            seen_deal_keys.add(key)
            deals.append(deal)

    return deals


def normalize_url(url: str | None, base_url: str = "https://www.coop.se") -> str | None:
    """Turn a relative API url (e.g. '/recept/foo/') into an absolute one."""
    if url and url.startswith("/"):
        return base_url + url
    return url


def parse_quantity_and_unit(text: str) -> tuple[str, str, str]:
    """Parse quantity, unit and name from a text like '2 st mjölk'."""
    sorted_units = sorted(VALID_UNITS, key=len, reverse=True)
    units_pattern = "|".join(re.escape(u) for u in sorted_units)
    match = re.match(
        rf"^(\d+(?:[.,]\d+)?)\s*({units_pattern})\s+(.+)$", text, re.IGNORECASE
    )
    if match:
        quantity = match.group(1).replace(",", ".")
        unit = match.group(2).lower()
        name = match.group(3).strip()
        return quantity, unit, name
    else:
        num_match = re.match(r"^(\d+(?:[.,]\d+)?)\s+(.+)$", text)
        if num_match:
            quantity = num_match.group(1).replace(",", ".")
            name = num_match.group(2).strip()
            return quantity, "", name
    return "1", "", text.strip()
