"""Game engine — location-to-location movement across all 42 places."""

import random
from characters.hero import ram
from systems.order_management import OrderManager
from systems.room_manager import RoomManager
from town.map_data import LOCATIONS, get_location
from systems.weather import TimeOfDaySystem, WeatherSystem
# from town.travel_system import TravelSystem, NavigationHelper


# ---------------------------------------------------------------------------
# Full location graph  (all 42 places, bidirectional)
#
# Layout (south → north):
#
#   RIVERBANK ──── MARKET ──── RAILWAY
#       |             |            |
#    OLDTOWN ──── INDUSTRIAL ──────┘
#                     |
#                 GREENHILLS
#
# Within each zone locations are wired street-by-street.
# Cross-zone edges are marked with a comment.
# ---------------------------------------------------------------------------

LOCATION_CONNECTIONS: dict[str, dict[str, str]] = {

    # ── RAILWAY ────────────────────────────────────────────────────────────
    # express_office is the start; station is the zone hub
    "express_office":       {"north": "station",
                             "east":  "police_booth"},
    "station":              {"south": "express_office",
                             "west":  "tea_stall_station",
                             "east":  "police_booth",
                             # cross-zone edges
                             "north": "freight_office",         # → industrial
                             "northwest": "vegetable_market",   # → market
                             "southeast": "freight_office"},    # symmetric back
    "tea_stall_station":    {"east":  "station"},
    "police_booth":         {"west":  "express_office",
                             "south": "station"},               # backtrack

    # ── MARKET ─────────────────────────────────────────────────────────────
    "vegetable_market":     {"southeast": "station",          # → railway
                             "north": "flower_shop",
                             "east":  "chai_stall",
                             "west":  "restaurant"},
    "flower_shop":          {"south": "vegetable_market",
                             "east":  "chai_stall",
                             "west":  "chai_stall",
                             "north": "sweets"},
    "chai_stall":           {"west":  "vegetable_market",
                             "east":  "flower_shop",
                             "south": "tea_shop",
                             "north": "post_office"},
    "restaurant":           {"east":  "vegetable_market",
                             "north": "pharmacy",
                             "west":  "clock_tower",          # → oldtown
                             "south": "tea_shop"},
    "pharmacy":             {"south": "restaurant",
                             "east":  "post_office",
                             "north": "library"},
    "post_office":          {"west":  "pharmacy",
                             "south": "chai_stall",
                             "east":  "electronics",
                             "north": "sweets"},
    "sweets":               {"south": "flower_shop",
                             "west":  "post_office",
                             "north": "library"},
    "tea_shop":             {"north": "chai_stall",
                             "west":  "restaurant",
                             "east":  "electronics"},
    "electronics":          {"west":  "post_office",
                             "south": "tea_shop",
                             "north": "library"},
    "library":              {"south": "pharmacy",
                             "west":  "sweets",
                             "east":  "electronics",
                             "north": "grandma_house"},       # → riverbank

    # ── RIVERBANK ──────────────────────────────────────────────────────────
    "grandma_house":        {"south": "library",              # → market
                             "east":  "bakery",
                             "north": "mehta_house"},
    "bakery":               {"west":  "grandma_house",
                             "east":  "well",
                             "north": "temple"},
    "well":                 {"west":  "bakery",
                             "east":  "flood_station",
                             "south": "school"},
    "flood_station":        {"west":  "well"},
    "temple":               {"south": "bakery",
                             "east":  "school"},
    "mehta_house":          {"south": "grandma_house",
                             "east":  "kapoor_house"},
    "kapoor_house":         {"west":  "mehta_house",
                             "south": "school"},
    "school":               {"north": "well",
                             "west":  "temple",
                             "east":  "kapoor_house",
                             "south": "clock_tower"},         # → oldtown

    # ── OLD TOWN ───────────────────────────────────────────────────────────
    "clock_tower":          {"east":  "restaurant",           # → market
                             "north": "school",               # → riverbank
                             "south": "antique_shop",
                             "west":  "historic_post"},
    "historic_post":        {"east":  "clock_tower",
                             "north": "abandoned_well",
                             "south": "oldtown_bakery"},
    "antique_shop":         {"north": "clock_tower",
                             "east":  "house_of_doors"},
    "abandoned_well":       {"south": "historic_post",
                             "east":  "house_of_doors"},
    "oldtown_bakery":       {"north": "historic_post",
                             "east":  "warehouses"},          # → industrial
    "house_of_doors":       {"west":  "antique_shop",
                             "north": "abandoned_well",
                             "east":  "museum"},
    "museum":               {"west":  "house_of_doors",
                             "north": "garage"},              # → industrial

    # ── INDUSTRIAL ─────────────────────────────────────────────────────────
    "warehouses":           {"west":  "oldtown_bakery",       # → oldtown
                             "north": "freight_office",
                             "east":  "cold_storage",
                             "south": "checkpost",            # → greenhills
                             "southwest": "garage"},
    "cold_storage":         {"west":  "warehouses",
                             "east":  "freight_office",
                             "north": "steel_factory"},
    "freight_office":       {"west":  "cold_storage",
                             "south": "warehouses",
                             "southeast": "station",          # → railway
                             "north": "power_plant"},
    "steel_factory":        {"south": "cold_storage",
                             "west":  "garage",
                             "east":  "abandoned_warehouse"},
    "garage":               {"east":  "steel_factory",
                             "north": "warehouses",
                             "south": "museum"},              # → oldtown
    "abandoned_warehouse":  {"west":  "steel_factory",
                             "north": "power_plant"},
    "power_plant":          {"south": "freight_office",
                             "west":  "abandoned_warehouse"},

    # ── GREEN HILLS ────────────────────────────────────────────────────────
    "checkpost":            {"south": "warehouses",           # → industrial
                             "north": "farm",
                             "east":  "rest_house"},
    "farm":                 {"south": "checkpost",
                             "east":  "rest_house"},
    "rest_house":           {"west":  "farm",
                             "south": "checkpost",
                             "east":  "temple_hills"},
    "temple_hills":         {"west":  "rest_house",
                             "south": "forest_hut"},
    "forest_hut":           {"north": "temple_hills",
                             "west":  "bunker"},
    "bunker":               {"east":  "forest_hut"},
}


class GameEngine:
    """Main game engine — location-graph movement + room interiors."""

    def __init__(self, player):
        self.player = player
        self.current_location = "express_office"
        self.player.set_location(self.current_location)

        self.order_manager  = OrderManager()
        self.time_system    = TimeOfDaySystem(10)
        self.weather_system = WeatherSystem()
        # self.travel_system  = TravelSystem()
        # self.nav_helper     = NavigationHelper(self.travel_system)
        self.room_manager   = RoomManager()

        self.current_order    = None
        self.has_item         = False
        self.current_item     = None
        self.reputation       = 0.0
        self.distance_traveled = 0

        self.current_order = self.order_manager.get_initial_order()

    # ------------------------------------------------------------------
    # Describe location
    # ------------------------------------------------------------------

    def describe_current_location(self) -> str:
        if self.room_manager.is_inside():
            return self.room_manager.look()

        loc = get_location(self.current_location)
        if not loc:
            return f"❌ Unknown location: {self.current_location}"

        out  = f"\n🗺️  [{loc['zone'].upper()}]\n"
        out += f"📍 {loc['name']}\n"
        out += f"   {loc['description']}\n"

        if loc.get('npcs'):
            out += f"\n   👥 NPCs: {', '.join(loc['npcs'])}\n"
        if loc.get('hazards'):
            out += f"   ⚠️  Hazards: {', '.join(loc['hazards'])}\n"
        if loc.get('special'):
            out += f"   ⭐ {loc['special']}\n"
        if loc.get('base_reward'):
            out += f"   💰 Base reward: ${loc['base_reward']}\n"

        # Show exits with destination names
        exits = LOCATION_CONNECTIONS.get(self.current_location, {})
        if exits:
            out += "\n   🛣️  Exits:\n"
            for direction, dest_key in exits.items():
                dest = get_location(dest_key)
                dest_name = dest['name'] if dest else dest_key
                out += f"      {direction:12s} → {dest_name}\n"

        if self.current_location in self.room_manager._buildings:
            out += "\n   🚪 Type 'enter' to go inside.\n"

        return out

    # ------------------------------------------------------------------
    # Outdoor movement — location to location
    # ------------------------------------------------------------------

    def move(self, direction: str) -> str:
        if self.room_manager.is_inside():
            return (
                "❌ You are inside a building. "
                "Use room directions or type 'exit' to leave."
            )

        exits = LOCATION_CONNECTIONS.get(self.current_location, {})
        dest_key = exits.get(direction.lower())

        if not dest_key:
            available = ", ".join(exits.keys()) or "none"
            return (
                f"❌ Cannot go '{direction}' from here.\n"
                f"   Available exits: {available}"
            )

        dest_loc = get_location(dest_key)
        if not dest_loc:
            return f"❌ Destination '{dest_key}' not found in map data."

       
       
        self.weather_system.next_delivery()

        self.current_location = dest_key
        self.player.set_location(dest_key)
        

        response  = f"\n🚴 {self.player.name} heads {direction.upper()}\n"
        response += f"   📍 Arrived: {dest_loc['name']} [{dest_loc['zone'].upper()}]\n"
        
        response += f"   🕐 Time:    {self.time_system.get_time_string()}\n"
        response += f"   🌤️  Weather: {self.weather_system.get_weather_string()}\n"

        
        if dest_key in self.room_manager._buildings:
            response += f"\n   🚪 Tip: type 'enter' to go inside.\n"

        if random.random() < 0.25 and not self.order_manager.get_active_orders():
            new_order = self.order_manager.get_random_order()
            if new_order:
                self.current_order = new_order
                response += f"\n📬 NEW ORDER!\n{self.current_order}\n"

        return response

    # ------------------------------------------------------------------
    # Room / building actions
    # ------------------------------------------------------------------

    def room_move(self, direction: str) -> str:
        return self.room_manager.move(direction)

    def enter_building(self) -> str:
        if self.room_manager.is_inside():
            return "ℹ️  Already inside. Type 'exit' to leave."
        return self.room_manager.enter(self.current_location)

    def exit_building(self) -> str:
        if not self.room_manager.is_inside():
            return "ℹ️  You are already outside."
        msg = self.room_manager.exit_building()
        return msg + "\n" + self.describe_current_location()

    def examine_item(self, item_name: str) -> str:
        return self.room_manager.examine(item_name)

    def take_item(self, item_name: str) -> str:
        return self.room_manager.take(item_name, self.player.inventory)

    def talk_to(self, npc_name: str) -> str:
        return self.room_manager.talk(npc_name)

    def unlock_room(self, room_id: str) -> str:
        return self.room_manager.unlock(room_id, self.player.inventory)

    def list_rooms(self) -> str:
        return self.room_manager.list_rooms()

    # ------------------------------------------------------------------
    # Deliveries
    # ------------------------------------------------------------------

    def pickup(self) -> str:
        if not self.current_order:
            return "❌ No active order. Type 'orders' to check."
        if self.current_order.status != "pending":
            return f"❌ Order already picked up. Status: {self.current_order.status}"

        current_loc = get_location(self.current_location)
        if current_loc['name'] != self.current_order.pickup_location:
            return f"❌ Wrong location! Go to: {self.current_order.pickup_location}"
        if current_loc['type'] not in ['pickup', 'pickup_delivery']:
            return f"❌ {current_loc['name']} is not a pickup point."

        self.order_manager.pickup_item(self.current_order)
        self.has_item    = True
        self.current_item = self.current_order.item

        return (
            f"✅ Picked up: {self.current_item}\n"
            f"   📍 Deliver to: {self.current_order.delivery_location}\n"
            f"   💰 Reward: ${self.current_order.reward}\n"
        )

    def deliver(self) -> str:
        if not self.current_order:
            return "❌ No active order."
        if self.current_order.status != "picked_up":
            return "❌ Item not picked up yet. Use 'pickup' first."

        current_loc = get_location(self.current_location)
        if current_loc['name'] != self.current_order.delivery_location:
            return f"❌ Wrong location! Go to: {self.current_order.delivery_location}"
        if current_loc['type'] not in ['delivery', 'pickup_delivery']:
            return f"❌ {current_loc['name']} is not a delivery point."

        self.order_manager.complete_delivery(self.current_order)
        self.has_item     = False
        self.current_item = None

        reward   = self.current_order.reward
        response = (
            f"✅ Delivery complete!\n"
            f"   💰 +${reward} (Total: ${self.order_manager.get_total_earnings()})\n"
            f"   📊 Deliveries: {self.order_manager.get_completed_count()}\n"
        )

        if not self.order_manager.get_active_orders():
            new_order = self.order_manager.get_random_order()
            if new_order:
                self.current_order = new_order
                response += f"\n📬 NEW ORDER:\n{new_order}\n"
            else:
                self.current_order = None
                response += "\n✨ All orders completed!"

        return response

    # ------------------------------------------------------------------
    # Info commands
    # ------------------------------------------------------------------

    def show_status(self) -> str:
        loc = get_location(self.current_location)
        r  = f"\n{'='*50}\n"
        r += f"👤 {self.player.name} — Delivery Person\n"
        r += f"{'='*50}\n"
        r += f"❤️  Health:   {self.player.health}\n"
        r += f"⚔️  Strength: {self.player.strength}\n"
        r += f"📍 Location: {loc['name']} [{loc['zone'].upper()}]\n"
        if self.room_manager.is_inside():
            room = self.room_manager._active.current_room
            if room:
                r += f"🏠 Room:     {room.name}\n"
        r += f"🕐 Time:     {self.time_system.get_time_string()}\n"
        r += f"🌤️  Weather:  {self.weather_system.get_weather_string()}\n"
        r += f"📦 Carrying: {self.current_item or 'nothing'}\n"
        if self.player.inventory:
            r += f"🎒 Inventory: {', '.join(self.player.inventory)}\n"
        r += f"💰 Earnings: ${self.order_manager.get_total_earnings()}\n"
        r += f"📊 Deliveries: {self.order_manager.get_completed_count()}\n"
        r += f"🏆 Reputation: {self.reputation:.1f}\n"
        r += f"{'='*50}\n"
        return r

    def show_orders(self) -> str:
        active = self.order_manager.get_active_orders()
        if not active:
            return "📭 No active orders."
        r = "📋 ACTIVE ORDERS:\n"
        for o in active:
            r += f"\n   #{o.order_id}: {o.item}\n"
            r += f"   Pickup:  {o.pickup_location}\n"
            r += f"   Deliver: {o.delivery_location}\n"
            r += f"   Reward:  ${o.reward}  |  Status: {o.status}\n"
        return r

    def show_map_info(self) -> str:
        """Show exits from current location with destination names."""
        loc   = get_location(self.current_location)
        exits = LOCATION_CONNECTIONS.get(self.current_location, {})
        r  = f"\n📍 {loc['name']} [{loc['zone'].upper()}]\n"
        r += "   Exits:\n"
        for direction, dest_key in exits.items():
            dest = get_location(dest_key)
            name = dest['name'] if dest else dest_key
            zone = f"[{dest['zone'].upper()}]" if dest else ""
            r += f"      {direction:12s} → {name} {zone}\n"
        return r


# ---------------------------------------------------------------------------
# start_game
# ---------------------------------------------------------------------------

def start_game():
    engine = GameEngine(ram)

    print("\n" + "="*60)
    print(f"🚚 Welcome to Rampur Delivery Service, {ram.name}!")
    print("="*60)
    print(engine.show_status())
    print(engine.show_orders())
    print(engine.describe_current_location())

    ALL_DIRECTIONS = {
        "north", "south", "east", "west",
        "northeast", "northwest", "southeast", "southwest",
        "in", "out", "upstairs", "downstairs", "back", "front",
    }

    def dispatch(command: str):
        parts = command.strip().lower().split(None, 1)
        verb  = parts[0] if parts else ""
        arg   = parts[1] if len(parts) > 1 else ""

        # Directions: route to room or outdoor movement
        if verb in ALL_DIRECTIONS:
            if engine.room_manager.is_inside():
                return engine.room_move(verb)
            return engine.move(verb)

        if verb == "enter":   return engine.enter_building()
        if verb == "exit":    return engine.exit_building()
        if verb == "look":    return engine.describe_current_location()
        if verb == "map":     return engine.show_map_info()
        if verb == "status":  return engine.show_status()
        if verb == "orders":  return engine.show_orders()
        if verb == "pickup":  return engine.pickup()
        if verb == "deliver": return engine.deliver()
        if verb == "rooms":   return engine.list_rooms()
        if verb == "help":    return print_help()
        if verb == "quit":    return None

        if verb == "examine" and arg: return engine.examine_item(arg)
        if verb == "take"    and arg: return engine.take_item(arg)
        if verb == "talk"    and arg: return engine.talk_to(arg)
        if verb == "unlock"  and arg: return engine.unlock_room(arg)

        return f"❌ Unknown command '{command}'. Type 'help' for commands."

    while True:
        command = input("\n> ").strip().lower()
        if command == "quit":
            print(f"\n👋 Goodbye, {ram.name}!")
            print(f"   {engine.order_manager.get_completed_count()} deliveries "
                  f"| ${engine.order_manager.get_total_earnings()} earned")
            break
        result = dispatch(command)
        if result:
            print(result)


def print_help():
    print("""
🎮 RAMPUR DELIVERY — COMMANDS

Outdoor movement (travels between individual locations):
  north / south / east / west       Standard directions
  northeast / northwest / ...       Diagonal directions (some locations)
  map                               Show all exits from current spot

Indoor (inside a building):
  enter                             Enter building at current location
  exit                              Step back outside
  in / out / upstairs / downstairs  Room-specific directions
  look                              Describe current room
  examine <item>                    Inspect an item
  take <item>                       Pick it up
  talk <npc name>                   Talk to an NPC
  unlock <room_id>                  Unlock a locked room
  rooms                             List all rooms in this building

Deliveries:
  orders                            Show active orders
  pickup                            Pick up at current location
  deliver                           Complete delivery

Info:
  status                            Stats, location, inventory
  help                              This message
  quit                              Exit
""")