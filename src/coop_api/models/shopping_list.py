"""Shopping list models."""

from dataclasses import asdict, dataclass, field
from enum import IntEnum
from typing import Any


class ShoppingListActionType(IntEnum):
    """Action types for shopping list operations."""

    ADD = 0
    UPDATE = 1
    DELETE = 2


@dataclass
class ShoppingListItem:
    """An item in a shopping list."""

    id: str = ""
    name: str = ""
    quantity: str = ""
    unit: str = ""
    placement: str = "Övrigt"
    checked: bool = False
    external_ingredient_id: str | int | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ShoppingListItem":
        return cls(
            id=str(data.get("ID") or data.get("id") or data.get("productId") or ""),
            name=str(data.get("Name") or data.get("name") or data.get("text") or "Vara"),
            quantity=str(data.get("Quantity") or data.get("quantity") or ""),
            unit=str(data.get("Unit") or data.get("unit") or ""),
            placement=str(data.get("Placement") or data.get("placement") or "Övrigt"),
            checked=bool(data.get("Checked") or data.get("isChecked") or data.get("checked", False)),
            external_ingredient_id=data.get("ExternalIngredientID") or data.get("externalIngredientID"),
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    model_dump = to_dict

    def to_action_product(self, shopping_list_id: str | int) -> dict[str, Any]:
        """Convert to product format for API actions."""
        product: dict[str, Any] = {
            "id": self.id if self.id.isdigit() else self.id,
            "shoppingListID": str(shopping_list_id),
            "name": self.name,
        }
        if self.quantity:
            product["quantity"] = self.quantity
        if self.unit:
            product["unit"] = self.unit
        if self.placement:
            product["placement"] = self.placement
        if self.checked:
            product["checked"] = True
        if self.external_ingredient_id is not None:
            product["externalIngredientID"] = self.external_ingredient_id
        return product


@dataclass
class ShoppingList:
    """A shopping list with items."""

    id: str = ""
    name: str = "Inköpslista"
    items: list[ShoppingListItem] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ShoppingList":
        items = []
        for item_data in data.get("Products") or data.get("products") or data.get("items") or []:
            if isinstance(item_data, dict):
                items.append(ShoppingListItem.from_dict(item_data))
        return cls(
            id=str(data.get("ID") or data.get("id") or data.get("shoppingListID") or data.get("shoppingListId") or data.get("listId") or ""),
            name=str(data.get("Name") or data.get("name") or data.get("title") or "Inköpslista"),
            items=items,
            raw=data,
        )

    @property
    def total_items(self) -> int:
        return len(self.items)

    @property
    def unchecked_items(self) -> int:
        return sum(1 for item in self.items if not item.checked)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    model_dump = to_dict


@dataclass
class ShoppingListAction:
    """An action to perform on a shopping list."""

    action_type: ShoppingListActionType
    shopping_list_id: str | int
    products: list[ShoppingListItem] | None = None
    product_ids: list[str] | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to API request format."""
        action: dict[str, Any] = {
            "actionType": int(self.action_type),
            "shoppingListID": str(self.shopping_list_id),
        }
        if self.products:
            action["Products"] = [p.to_action_product(self.shopping_list_id) for p in self.products]
        if self.product_ids:
            action["productIDs"] = [str(pid) for pid in self.product_ids]
        return action

    model_dump = to_dict
