"""Room management system for Rampur Delivery.

Manages sub-locations (rooms) within buildings. Each top-level LOCATION in
map_data.py can contain one or more rooms that the player can enter, explore,
and interact with.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


# ---------------------------------------------------------------------------
# Room data
# ---------------------------------------------------------------------------

@dataclass
class RoomItem:
    """An item that can sit in a room."""
    name: str
    description: str
    pickable: bool = False        # Can player pick it up?
    interact_message: str = ""    # Shown when player examines it


@dataclass
class RoomNPC:
    """An NPC that occupies a room."""
    name: str
    greeting: str
    dialogue: list[str] = field(default_factory=list)
    _dialogue_index: int = field(default=0, repr=False, init=False)

    def next_line(self) -> str:
        if not self.dialogue:
            return self.greeting
        line = self.dialogue[self._dialogue_index]
        self._dialogue_index = (self._dialogue_index + 1) % len(self.dialogue)
        return line


@dataclass
class Room:
    """A single room inside a building / location."""
    room_id: str
    name: str
    description: str
    exits: dict[str, str] = field(default_factory=dict)   # direction -> room_id
    items: list[RoomItem] = field(default_factory=list)
    npcs: list[RoomNPC] = field(default_factory=list)
    is_locked: bool = False
    unlock_item: str = ""         # Item name required to unlock
    visited: bool = False

    # ---- helpers ----

    def describe(self) -> str:
        lines: list[str] = [f"\n🏠 {self.name}", f"   {self.description}"]

        if self.npcs:
            names = ", ".join(n.name for n in self.npcs)
            lines.append(f"\n   👤 Here: {names}")

        if self.items:
            item_names = ", ".join(i.name for i in self.items)
            lines.append(f"   📦 You see: {item_names}")

        if self.exits:
            exit_list = ", ".join(
                f"{d.capitalize()} → {rid}" for d, rid in self.exits.items()
            )
            lines.append(f"   🚪 Exits: {exit_list}")
        else:
            lines.append("   🚪 No other exits from here.")

        return "\n".join(lines)

    def get_item(self, item_name: str) -> Optional[RoomItem]:
        for item in self.items:
            if item.name.lower() == item_name.lower():
                return item
        return None

    def get_npc(self, npc_name: str) -> Optional[RoomNPC]:
        for npc in self.npcs:
            if npc.name.lower() == npc_name.lower():
                return npc
        return None

    def remove_item(self, item: RoomItem) -> bool:
        if item in self.items:
            self.items.remove(item)
            return True
        return False


# ---------------------------------------------------------------------------
# Building — a named container of rooms
# ---------------------------------------------------------------------------

class Building:
    """Holds all rooms for one map location and tracks the current room."""

    def __init__(self, location_key: str, entry_room_id: str):
        self.location_key = location_key
        self.entry_room_id = entry_room_id
        self._rooms: dict[str, Room] = {}
        self._current_room_id: str = entry_room_id

    # ---- building construction ----

    def add_room(self, room: Room) -> "Building":
        self._rooms[room.room_id] = room
        return self          # fluent interface

    # ---- navigation ----

    @property
    def current_room(self) -> Optional[Room]:
        return self._rooms.get(self._current_room_id)

    def move(self, direction: str) -> str:
        room = self.current_room
        if room is None:
            return "❌ You are not in a valid room."

        direction = direction.lower()
        if direction not in room.exits:
            available = ", ".join(room.exits.keys()) or "none"
            return f"❌ Cannot go {direction!r}. Exits: {available}"

        target_id = room.exits[direction]
        target_room = self._rooms.get(target_id)

        if target_room is None:
            return f"❌ Room '{target_id}' does not exist."

        if target_room.is_locked:
            if target_room.unlock_item:
                return (
                    f"🔒 {target_room.name} is locked. "
                    f"You need: {target_room.unlock_item}"
                )
            return f"🔒 {target_room.name} is locked."

        self._current_room_id = target_id
        target_room.visited = True
        return target_room.describe()

    def go_to_entry(self) -> str:
        self._current_room_id = self.entry_room_id
        room = self.current_room
        if room:
            room.visited = True
            return room.describe()
        return "❌ Entry room not found."

    # ---- interaction ----

    def examine(self, item_name: str) -> str:
        room = self.current_room
        if room is None:
            return "❌ No room to examine."
        item = room.get_item(item_name)
        if item is None:
            return f"❌ No item called '{item_name}' here."
        return f"🔍 {item.name}: {item.interact_message or item.description}"

    def take(self, item_name: str, player_inventory: list) -> str:
        room = self.current_room
        if room is None:
            return "❌ No room to take from."
        item = room.get_item(item_name)
        if item is None:
            return f"❌ '{item_name}' is not here."
        if not item.pickable:
            return f"❌ You can't take {item.name}."
        room.remove_item(item)
        player_inventory.append(item.name)
        return f"✅ You pick up {item.name}."

    def talk(self, npc_name: str) -> str:
        room = self.current_room
        if room is None:
            return "❌ No room to talk in."
        npc = room.get_npc(npc_name)
        if npc is None:
            return f"❌ '{npc_name}' is not here."
        return f"💬 {npc.name}: \"{npc.next_line()}\""

    def unlock(self, room_id: str, player_inventory: list) -> str:
        target = self._rooms.get(room_id)
        if target is None:
            return f"❌ Room '{room_id}' not found."
        if not target.is_locked:
            return f"ℹ️  {target.name} is already unlocked."
        if target.unlock_item and target.unlock_item not in player_inventory:
            return f"🔒 You need '{target.unlock_item}' to unlock {target.name}."
        target.is_locked = False
        return f"🔓 {target.name} is now unlocked!"

    # ---- utility ----

    def list_rooms(self) -> str:
        lines = [f"🏢 Rooms in {self.location_key}:"]
        for room in self._rooms.values():
            status = "✅" if room.visited else "❓"
            lock = " 🔒" if room.is_locked else ""
            lines.append(f"   {status} {room.room_id}: {room.name}{lock}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# RoomManager — top-level registry of all buildings
# ---------------------------------------------------------------------------

class RoomManager:
    """Central registry for all buildings and their rooms.

    Keeps track of which location (building) the player is currently inside,
    and delegates navigation / interaction to the active Building.
    """

    def __init__(self):
        self._buildings: dict[str, Building] = {}
        self._active_location: Optional[str] = None
        self._build_all()

    # ---- building registry ----

    def register(self, building: Building) -> None:
        self._buildings[building.location_key] = building

    def enter(self, location_key: str) -> str:
        if location_key not in self._buildings:
            return f"❌ No interior for '{location_key}'."
        self._active_location = location_key
        building = self._buildings[location_key]
        return f"🚪 You enter {location_key}.\n" + building.go_to_entry()

    def exit_building(self) -> str:
        if self._active_location is None:
            return "ℹ️  You are not inside any building."
        name = self._active_location
        self._active_location = None
        return f"🚪 You leave {name} and step outside."

    def is_inside(self) -> bool:
        return self._active_location is not None

    # ---- pass-through actions to active building ----

    @property
    def _active(self) -> Optional[Building]:
        if self._active_location:
            return self._buildings.get(self._active_location)
        return None

    def move(self, direction: str) -> str:
        if self._active is None:
            return "ℹ️  You are not inside a building. Move between zones instead."
        return self._active.move(direction)

    def look(self) -> str:
        if self._active is None:
            return "ℹ️  You are outdoors. Use 'look' on the game engine."
        room = self._active.current_room
        return room.describe() if room else "❌ Room not found."

    def examine(self, item_name: str) -> str:
        if self._active is None:
            return "ℹ️  Nothing to examine indoors — you are outside."
        return self._active.examine(item_name)

    def take(self, item_name: str, player_inventory: list) -> str:
        if self._active is None:
            return "ℹ️  Nothing to take — you are outside."
        return self._active.take(item_name, player_inventory)

    def talk(self, npc_name: str) -> str:
        if self._active is None:
            return "ℹ️  No one to talk to — you are outside."
        return self._active.talk(npc_name)

    def unlock(self, room_id: str, player_inventory: list) -> str:
        if self._active is None:
            return "ℹ️  You are not inside a building."
        return self._active.unlock(room_id, player_inventory)

    def list_rooms(self) -> str:
        if self._active is None:
            return "ℹ️  You are not inside a building."
        return self._active.list_rooms()

    # ---- build all buildings ----

    def _build_all(self) -> None:
        """Define every interior. Add new buildings here."""

        # ── Town Pharmacy ──────────────────────────────────────────────────
        pharmacy = Building("pharmacy", "pharmacy_front")
        pharmacy.add_room(Room(
            "pharmacy_front",
            "Pharmacy Entrance",
            "Bright shelves of medicines line the walls. The air smells of antiseptic.",
            exits={"in": "pharmacy_counter"},
            items=[
                RoomItem("Notice Board", "Pinned with health advisories.",
                         interact_message="'Drink ORS during heatwaves.'"),
            ],
            npcs=[
                RoomNPC("Pharmacist Verma", "Welcome! How can I help you?",
                        dialogue=[
                            "Your package is ready on the counter.",
                            "Handle with care — it's temperature-sensitive.",
                            "Stay safe out there!",
                        ]),
            ],
        ))
        pharmacy.add_room(Room(
            "pharmacy_counter",
            "Dispensing Counter",
            "Verma hands over parcels across a wide wooden counter.",
            exits={"out": "pharmacy_front"},
            items=[
                RoomItem("Medicine Parcel", "Sealed white parcel. Fragile.",
                         pickable=True,
                         interact_message="Labelled: 'Handle gently. Store below 25°C.'"),
            ],
        ))
        self.register(pharmacy)

        # ── Green Garden Restaurant ────────────────────────────────────────
        restaurant = Building("restaurant", "restaurant_entrance")
        restaurant.add_room(Room(
            "restaurant_entrance",
            "Restaurant Entrance",
            "Warm aromas of spices drift from the kitchen. A busy dining hall stretches ahead.",
            exits={"in": "restaurant_kitchen", "upstairs": "restaurant_office"},
            items=[
                RoomItem("Menu Board", "Today's specials chalked on slate.",
                         interact_message="Dal makhani, biryani, and gulab jamun today!"),
            ],
            npcs=[
                RoomNPC("Waiter Ravi", "Table for one?",
                        dialogue=[
                            "Chef Amar is in the kitchen.",
                            "The biryani sells out fast — get here early!",
                        ]),
            ],
        ))
        restaurant.add_room(Room(
            "restaurant_kitchen",
            "Kitchen",
            "Steaming pots and a sizzling tawa. Chef Amar moves with precision.",
            exits={"out": "restaurant_entrance"},
            npcs=[
                RoomNPC("Chef Amar", "Delivery ready! Don't let it get cold.",
                        dialogue=[
                            "Two orders of biryani, packed and sealed.",
                            "Tell the customer — eat within the hour!",
                            "Come back anytime. We always have work.",
                        ]),
            ],
            items=[
                RoomItem("Food Parcel", "Tiffin boxes packed in a cloth bag.",
                         pickable=True,
                         interact_message="Still warm. Handle upright."),
            ],
        ))
        restaurant.add_room(Room(
            "restaurant_office",
            "Manager's Office",
            "A cluttered desk with bills and receipts. A safe sits in the corner.",
            exits={"downstairs": "restaurant_entrance"},
            is_locked=True,
            unlock_item="Office Key",
            items=[
                RoomItem("Safe", "Heavy steel safe.",
                         interact_message="Locked with a combination dial."),
            ],
        ))
        self.register(restaurant)

        # ── Rampur Railway Station ─────────────────────────────────────────
        station = Building("station", "station_main_hall")
        station.add_room(Room(
            "station_main_hall",
            "Main Hall",
            "Crowds rush past. The departure board flickers with train names.",
            exits={"north": "station_platform_1", "east": "station_parcel_office"},
            npcs=[
                RoomNPC("Station Master", "Platform 1 for the express!",
                        dialogue=[
                            "Keep your ticket ready.",
                            "No loitering on the tracks.",
                        ]),
            ],
            items=[
                RoomItem("Departure Board", "Lists trains and platforms.",
                         interact_message="Rampur Express: Platform 1 — On Time."),
            ],
        ))
        station.add_room(Room(
            "station_platform_1",
            "Platform 1",
            "The smell of coal and chai. A train idles at the far end.",
            exits={"south": "station_main_hall"},
            items=[
                RoomItem("Chai Cart", "Hot chai in clay cups.",
                         interact_message="'One chai, five rupees.' Refreshing!"),
            ],
            npcs=[
                RoomNPC("Chai Wallah", "Chai! Chai garam!",
                        dialogue=["Best chai in Rampur!", "Platform 2 is closed today."]),
            ],
        ))
        station.add_room(Room(
            "station_parcel_office",
            "Parcel Office",
            "Shelves of tagged parcels. A clerk stamps papers furiously.",
            exits={"west": "station_main_hall"},
            npcs=[
                RoomNPC("Parcel Clerk", "Sign here for your pickup.",
                        dialogue=[
                            "Parcel 47-B is ready.",
                            "Handle that one carefully — fragile.",
                        ]),
            ],
            items=[
                RoomItem("Station Parcel", "Labelled '47-B — FRAGILE'.",
                         pickable=True,
                         interact_message="Wrapped in brown paper. Stickered 'This side up'."),
            ],
        ))
        self.register(station)

        # ── Rampur Express Office (Ram's base) ─────────────────────────────
        office = Building("express_office", "office_lobby")
        office.add_room(Room(
            "office_lobby",
            "Express Office Lobby",
            "A modest room with a desk and delivery schedules pinned to the wall.",
            exits={"back": "office_storage"},
            npcs=[
                RoomNPC("Boss Mr. Desai", "Ready for today's routes, Ram?",
                        dialogue=[
                            "Priority deliveries first. Check the board.",
                            "Good weather today — use it wisely.",
                            "Mrs. Kapoor tips well. Don't keep her waiting.",
                        ]),
            ],
            items=[
                RoomItem("Schedule Board", "Today's delivery priority list.",
                         interact_message="1. Cold Storage → Steel Factory  2. Bakery → Mrs. Kapoor"),
            ],
        ))
        office.add_room(Room(
            "office_storage",
            "Storage Room",
            "Shelves of spare parts, packing materials, and a locked box.",
            exits={"front": "office_lobby"},
            items=[
                RoomItem("Office Key", "Labeled 'Restaurant Office'.",
                         pickable=True,
                         interact_message="A small brass key on a ring."),
                RoomItem("First Aid Kit", "Basic medical supplies.",
                         pickable=True,
                         interact_message="Bandages, antiseptic, and paracetamol."),
                RoomItem("Locked Box", "Heavy steel lockbox.",
                         interact_message="Requires a combination. Mr. Desai probably knows it."),
            ],
        ))
        self.register(office)

        # ── Riverside Bakery ───────────────────────────────────────────────
        bakery = Building("bakery", "bakery_shop")
        bakery.add_room(Room(
            "bakery_shop",
            "Bakery Shop Front",
            "Glass display cases show fresh loaves, buns, and pastries.",
            exits={"back": "bakery_oven_room"},
            npcs=[
                RoomNPC("Baker Ramesh", "Fresh batch just out!",
                        dialogue=[
                            "The wedding cake needs careful handling.",
                            "Deliver before noon — they're expecting it.",
                            "Don't tilt the cake box. Seriously.",
                        ]),
            ],
            items=[
                RoomItem("Bread Loaf", "A warm, golden loaf.",
                         pickable=True,
                         interact_message="Still warm from the oven."),
                RoomItem("Cake Box", "Large box marked 'Wedding Cake — FRAGILE'.",
                         pickable=True,
                         interact_message="Very heavy. Keep level at all times."),
            ],
        ))
        bakery.add_room(Room(
            "bakery_oven_room",
            "Oven Room",
            "Heat radiates from two large clay ovens. The smell is incredible.",
            exits={"front": "bakery_shop"},
            items=[
                RoomItem("Ingredients List", "Ramesh's personal recipes.",
                         interact_message="A handwritten list — flour, sugar, cardamom, rose water..."),
            ],
        ))
        self.register(bakery)