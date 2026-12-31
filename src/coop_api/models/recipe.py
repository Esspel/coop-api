"""Recipe models."""

from dataclasses import asdict, dataclass, field
from typing import Any


def _coop_id(value: Any) -> Any:
    """Return ints for digit-only strings so JSON rows match the API shape."""
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return value


@dataclass
class RecipeIngredient:
    """An ingredient in a recipe."""

    name: str = ""
    quantity: str = ""
    unit: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RecipeIngredient":
        return cls(
            name=str(data.get("name") or ""),
            quantity=str(data.get("quantity", "") or ""),
            unit=str(data.get("unit", "") or ""),
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    model_dump = to_dict


@dataclass
class CookingInstruction:
    """A cooking instruction step."""

    step: int = 0
    text: str = ""
    raw: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any], step: int) -> "CookingInstruction":
        return cls(
            step=step,
            text=str(data.get("text") or data.get("description") or ""),
            raw=str(data),
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    model_dump = to_dict


@dataclass
class RecipePart:
    """A part of a recipe (some recipes have multiple parts)."""

    id: str = ""
    name: str = ""
    ingredients: list[RecipeIngredient] = field(default_factory=list)
    cooking_instructions: list[CookingInstruction] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RecipePart":
        ingredients = []
        for ing in data.get("ingredients") or []:
            if isinstance(ing, dict):
                ingredients.append(RecipeIngredient.from_dict(ing))

        instructions = []
        raw_instructions = data.get("cookingInstructions") or ""
        if isinstance(raw_instructions, str):
            import re

            raw_instructions = re.sub(r"<[^>]+>", "", raw_instructions)
            steps = [s.strip() for s in re.split(r"[\n]+", raw_instructions) if s.strip()]
            for i, step_text in enumerate(steps):
                instructions.append(CookingInstruction(step=i + 1, text=step_text, raw=raw_instructions))

        return cls(
            id=str(data.get("id") or ""),
            name=str(data.get("name") or ""),
            ingredients=ingredients,
            cooking_instructions=instructions,
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    model_dump = to_dict


@dataclass
class RecipeItem:
    """A recipe item from search results."""

    id: int | str | None = None
    external_id: int | str | None = None
    name: str = ""
    description: str = ""
    url: str = ""
    image: str = ""
    rating: float | None = None
    cooking_time: int | None = None
    servings: int | None = None
    categories: list[str] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RecipeItem":
        return cls(
            id=data.get("id"),
            external_id=data.get("externalId"),
            name=str(data.get("name") or ""),
            description=str(data.get("preamble") or data.get("description") or data.get("alternative_title") or ""),
            url=str(data.get("url") or ""),
            image=str(data.get("image_url") or data.get("imageUrl") or ""),
            rating=float(data["average_rating"]) if data.get("average_rating") is not None else None,
            cooking_time=data.get("cooking_time"),
            servings=data.get("yield_value"),
            categories=data.get("categories") or [],
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    model_dump = to_dict


@dataclass
class RecipeSearchResult:
    """Recipe search results with facets."""

    total: int | None = None
    items: list[RecipeItem] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RecipeSearchResult":
        results = data.get("results") or {}
        items = []
        for item_data in results.get("items") or []:
            if isinstance(item_data, dict):
                items.append(RecipeItem.from_dict(item_data))

        # Extract categories from facets
        categories = []
        for facet in results.get("facets") or []:
            for item in facet.get("values") or []:
                if isinstance(item, dict):
                    name = item.get("name")
                    if name and name not in categories:
                        categories.append(name)

        return cls(
            total=results.get("count"),
            items=items,
            categories=categories,
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    model_dump = to_dict


@dataclass
class RecipeDetail:
    """Full recipe details from the detail API."""

    id: int | str | None = None
    external_id: int | str | None = None
    name: str = ""
    description: str = ""
    url: str = ""
    image: str = ""
    rating: float | None = None
    servings: int | None = None
    difficulty: str | None = None
    categories: list[str] = field(default_factory=list)
    ingredients: list[RecipeIngredient] = field(default_factory=list)
    instructions: list[str] = field(default_factory=list)
    prep_time: int | None = None
    cook_time: int | None = None
    total_time: int | None = None
    oven_temp: int | None = None
    yield_value: str = ""
    yield_unit: str = ""
    protein_gram: float | None = None
    carb_gram: float | None = None
    fat_gram: float | None = None
    parts: list[RecipePart] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RecipeDetail":
        # Extract all ingredients from all parts
        all_ingredients = []
        parts = []
        for part_data in data.get("recipePart") or []:
            if isinstance(part_data, dict):
                part = RecipePart.from_dict(part_data)
                parts.append(part)
                all_ingredients.extend(part.ingredients)

        # Extract cooking instructions
        raw_instructions = data.get("cookingInstructions") or ""
        if isinstance(raw_instructions, str):
            import re

            raw_instructions = re.sub(r"<[^>]+>", "", raw_instructions)
            steps = [s.strip() for s in re.split(r"[\n]+", raw_instructions) if s.strip()]
        else:
            steps = []

        # Live detail shape: numberOfServings is null and servings live in
        # yieldValue (float, e.g. 4.0); difficulty is only present as the
        # "Svårighetsgrad" entry of the nested categories list.
        servings = data.get("numberOfServings") or data.get("yieldValue")
        if isinstance(servings, float) and servings.is_integer():
            servings = int(servings)
        difficulty = data.get("difficulty")
        if not difficulty:
            for entry in data.get("categories") or []:
                if isinstance(entry, dict):
                    cats = entry.get("categories") or []
                    if len(cats) >= 2 and cats[0] == "Svårighetsgrad":
                        difficulty = cats[1]
                        break

        return cls(
            id=data.get("id") or int(data.get("externalId", 0)),
            external_id=data.get("externalId"),
            name=str(data.get("name") or ""),
            description=str(data.get("preamble") or data.get("alternativeTitle") or ""),
            url=str(data.get("url") or ""),
            image=str(data.get("imageUrl") or data.get("image_url") or ""),
            rating=float(data["avgRating"]) if data.get("avgRating") is not None else None,
            servings=servings,
            difficulty=str(difficulty) if difficulty else None,
            categories=data.get("categories", []),
            ingredients=all_ingredients,
            instructions=steps,
            prep_time=data.get("preparationTime"),
            cook_time=data.get("cookingTime"),
            total_time=data.get("totalTime"),
            oven_temp=data.get("ovenTemperature"),
            yield_value=str(data.get("yieldValue") or ""),
            yield_unit=str(data.get("yieldUnit") or ""),
            protein_gram=float(data["proteinGram"]) if data.get("proteinGram") is not None else None,
            carb_gram=float(data["carbGram"]) if data.get("carbGram") is not None else None,
            fat_gram=float(data["fatGram"]) if data.get("fatGram") is not None else None,
            parts=parts,
            raw=data,
        )

    def to_shopping_list_rows(self) -> list[dict[str, Any]]:
        """Build ProductRequest rows for POST /digital/shoppinglist/{list}/recipe/{recipe}.

        The shopping-list API expects the *internal* recipe id plus the
        *external* ingredient/product id, unlike the public recipe detail
        (which is addressed by the external recipe id). Rows are built from
        recipePart/ingredients so quantity, unit, placement and the
        ecological flag come from the same source as the detail response.
        """
        rows: list[dict[str, Any]] = []
        recipe_id = _coop_id(self.id)
        for part in self.parts or []:
            for ing in part.ingredients:
                raw = ing.raw if isinstance(ing.raw, dict) else {}
                ing_meta = raw.get("ingredient")
                meta = ing_meta if isinstance(ing_meta, dict) else {}
                name = str(meta.get("singularName") or ing.name or "")
                external_id = _coop_id(meta.get("externalId"))
                if external_id is None:
                    external_id = _coop_id(raw.get("externalIngredientID"))
                rows.append(
                    {
                        "recipeId": recipe_id,
                        "externalIngredientID": external_id,
                        "id": 0,
                        "name": name,
                        "quantity": ing.quantity,
                        "unit": ing.unit or None,
                        "placement": str(meta.get("placement") or ""),
                        "pluralName": str(meta.get("pluralName") or name),
                        "availableAsEcological": bool(meta.get("hasOrganicAlternative")),
                        "checked": False,
                        "ean": None,
                    }
                )
        return rows

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    model_dump = to_dict
