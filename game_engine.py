"""Game engine for managing exploration and navigation with full map integration."""

import random
from characters.hero import ram
from systems.order_management import OrderManager
from town.map_data import LOCATIONS, get_location
from systems.weather import TimeOfDaySystem, WeatherSystem
from town.travel_system import TravelSystem, NavigationHelper
from town.hazards import get_hazard


class GameEngine:
    """Main game engine with full map, weather, and time integration."""
    
    def __init__(self, player):
        self.player = player
        self.current_location = "express_office"  # Start at Ram's base
        self.player.set_location(self.current_location)
        
        # Initialize systems
        self.order_manager = OrderManager()
        self.time_system = TimeOfDaySystem(10)  # Start at 10 AM
        self.weather_system = WeatherSystem()
        self.travel_system = TravelSystem()
        self.nav_helper = NavigationHelper(self.travel_system)
        
        # Game state
        self.current_order = None
        self.has_item = False
        self.current_item = None
        self.reputation = 0.0
        self.distance_traveled = 0
        
        # Get first order
        self.current_order = self.order_manager.get_initial_order()

    def describe_current_location(self):
        """Describe current location with new map system."""
        location = get_location(self.current_location)
        if not location:
            return f"❌ Unknown location: {self.current_location}"
        
        output = f"\n🗺️  [{location['zone'].upper()}]\n"
        output += f"📍 {location['name']}\n"
        output += f"   {location['description']}\n"
        
        # Show NPCs
        if location.get('npcs'):
            output += f"\n   👥 NPCs: {', '.join(location['npcs'])}\n"
        
        # Show hazards in this location
        if location.get('hazards'):
            output += f"   ⚠️  Hazards here: {', '.join(location['hazards'])}\n"
        
        # Show special notes
        if location.get('special'):
            output += f"   ⭐ {location['special']}\n"
        
        # Show reward for deliveries from here
        if location.get('base_reward'):
            output += f"   💰 Base reward: ${location['base_reward']}\n"
        
        return output

    def move(self, direction):
        """Move to adjacent location using real map system."""
        direction_lower = direction.lower()
        
        # Map connections - simplified for navigation
        connections = self._get_zone_connections()
        current_zone = get_location(self.current_location)['zone']
        
        if current_zone not in connections or direction_lower not in connections[current_zone]:
            available = ", ".join(connections.get(current_zone, {}).keys())
            return f"❌ You cannot go {direction}. Available directions: {available or 'none'}"
        
        destination_zone = connections[current_zone][direction_lower]
        
        # Find a good location in destination zone
        destination_location = self._find_location_in_zone(destination_zone)
        if not destination_location:
            return f"❌ Cannot find destination in {destination_zone}"
        
        # Calculate travel time with all modifiers
        travel_time, hazard_messages = self.travel_system.calculate_travel_time(
            self.current_location,
            destination_location,
            self.weather_system.current_weather,
            self.time_system.get_period(),
            get_location(self.current_location).get('hazards', [])
        )
        
        # Advance time
        time_minutes = travel_time / 60
        self.time_system.advance_time(time_minutes)
        self.distance_traveled += travel_time / 60
        
        # Maybe change weather
        self.weather_system.next_delivery()
        
        # Update location
        self.current_location = destination_location
        self.player.set_location(destination_location)
        self.nav_helper.add_visited(destination_location)
        
        # Build response
        dest_loc = get_location(destination_location)
        response = f"\n🚴 {self.player.name} travels {direction.upper()} to {dest_loc['zone'].upper()}\n"
        response += f"   ⏱️  Travel time: {travel_time//60}m {travel_time%60}s\n"
        response += f"   🕐 Current time: {self.time_system.get_time_string()}\n"
        response += f"   🌤️  Weather: {self.weather_system.get_weather_string()}\n"
        
        # Show hazards encountered
        if hazard_messages:
            response += f"\n   ⚠️  During travel:\n"
            for msg in hazard_messages:
                response += f"   {msg}\n"
        
        # Random new order chance
        if random.random() < 0.25 and len(self.order_manager.get_active_orders()) == 0:
            new_order = self.order_manager.get_random_order()
            if new_order:
                self.current_order = new_order
                response += f"\n📬 NEW ORDER!\n{self.current_order}\n"
        
        return response

    def _get_zone_connections(self):
        """Define how zones connect to each other."""
        return {
            "market": {
                "north": "industrial",
                "south": "riverbank",
                "west": "oldtown",
                "east": "railway"
            },
            "riverbank": {
                "north": "market",
                "west": "oldtown",
                "east": "railway"
            },
            "oldtown": {
                "east": "market",
                "south": "riverbank",
                "north": "industrial"
            },
            "industrial": {
                "south": "market",
                "west": "oldtown",
                "north": "greenhills",
                "east": "railway"
            },
            "greenhills": {
                "south": "industrial",
                "east": "railway"
            },
            "railway": {
                "west": "market",
                "north": "industrial",
                "south": "riverbank"
            }
        }

    def _find_location_in_zone(self, zone_key):
        """Find a major location in a zone."""
        for key, loc in LOCATIONS.items():
            if loc['zone'] == zone_key and loc['type'] in ['pickup', 'delivery', 'pickup_delivery']:
                return key
        # Fallback to any location in zone
        for key, loc in LOCATIONS.items():
            if loc['zone'] == zone_key:
                return key
        return None

    def pickup(self):
        """Pick up item at current location."""
        if not self.current_order:
            return "❌ No active order. Type 'orders' to check."
        
        if self.current_order.status != "pending":
            return f"❌ Order already picked up. Status: {self.current_order.status}"
        
        # Check if we're at the right location
        current_loc = get_location(self.current_location)
        if current_loc['name'] != self.current_order.pickup_location:
            return f"❌ Wrong location! Need to go to: {self.current_order.pickup_location}"
        
        if current_loc['type'] not in ['pickup', 'pickup_delivery']:
            return f"❌ Cannot pickup from {current_loc['name']} (not a pickup point)"
        
        # Pickup
        self.order_manager.pickup_item(self.current_order)
        self.has_item = True
        self.current_item = self.current_order.item
        
        response = f"✅ You pick up: {self.current_item}\n"
        response += f"   📍 Deliver to: {self.current_order.delivery_location}\n"
        response += f"   💰 Reward: ${self.current_order.reward}\n"
        
        return response

    def deliver(self):
        """Complete delivery at destination."""
        if not self.current_order:
            return "❌ No active order."
        
        if self.current_order.status != "picked_up":
            return "❌ Haven't picked up the item yet. Use 'pickup' command."
        
        # Check if we're at the right location
        current_loc = get_location(self.current_location)
        if current_loc['name'] != self.current_order.delivery_location:
            return f"❌ Wrong location! Need to go to: {self.current_order.delivery_location}"
        
        if current_loc['type'] not in ['delivery', 'pickup_delivery']:
            return f"❌ Cannot deliver to {current_loc['name']} (not a delivery point)"
        
        # Complete delivery
        self.order_manager.complete_delivery(self.current_order)
        self.has_item = False
        self.current_item = None
        
        reward = self.current_order.reward
        total_earnings = self.order_manager.get_total_earnings()
        completed = self.order_manager.get_completed_count()
        
        response = f"✅ Delivery complete!\n"
        response += f"   💰 +${reward} (Total: ${total_earnings})\n"
        response += f"   📊 Deliveries: {completed}\n"
        
        # Get next order
        if len(self.order_manager.get_active_orders()) == 0:
            new_order = self.order_manager.get_random_order()
            if new_order:
                self.current_order = new_order
                response += f"\n📬 NEW ORDER:\n{new_order}\n"
                response += f"   Pickup: {new_order.pickup_location}\n"
                response += f"   Delivery: {new_order.delivery_location}\n"
            else:
                self.current_order = None
                response += f"\n✨ All orders completed!"
        
        return response

    def show_status(self):
        """Show player status with all systems."""
        response = f"\n{'='*50}\n"
        response += f"👤 {self.player.name} - Delivery Person\n"
        response += f"{'='*50}\n"
        
        # Status
        response += f"❤️  Health: {self.player.health}\n"
        response += f"⚔️  Strength: {self.player.strength}\n"
        
        # Location & Time
        current_loc = get_location(self.current_location)
        response += f"📍 Location: {current_loc['name']} ({current_loc['zone'].upper()})\n"
        response += f"🕐 Time: {self.time_system.get_time_string()}\n"
        response += f"🌤️  Weather: {self.weather_system.get_weather_string()}\n"
        
        # Inventory
        if self.has_item:
            response += f"📦 Carrying: {self.current_item}\n"
        else:
            response += f"📦 Inventory: Empty\n"
        
        # Earnings
        response += f"💰 Total Earnings: ${self.order_manager.get_total_earnings()}\n"
        response += f"📊 Deliveries: {self.order_manager.get_completed_count()}\n"
        response += f"🏆 Reputation: {self.reputation:.1f}\n"
        
        response += f"{'='*50}\n"
        return response

    def show_orders(self):
        """Show active orders."""
        active = self.order_manager.get_active_orders()
        if not active:
            return "📭 No active orders. Check back later!"
        
        response = "📋 ACTIVE ORDERS:\n"
        for order in active:
            response += f"\n   Order #{order.order_id}: {order.item}\n"
            response += f"   Pickup: {order.pickup_location}\n"
            response += f"   Deliver to: {order.delivery_location}\n"
            response += f"   Reward: ${order.reward}\n"
            response += f"   Status: {order.status}\n"
        
        return response

    def show_map_info(self):
        """Show current zone information."""
        current_loc = get_location(self.current_location)
        zone_name = current_loc['zone']
        
        response = f"\n📍 Current Zone: {zone_name.upper()}\n"
        response += "   Connected to:\n"
        
        connections = self._get_zone_connections()
        for direction, dest_zone in connections.get(zone_name, {}).items():
            response += f"   • {direction.capitalize()}: {dest_zone.upper()}\n"
        
        return response


def start_game():
    """Start the game with full integration."""
    engine = GameEngine(ram)
    
    print("\n" + "="*60)
    print(f"🚚 Welcome to Rampur Delivery Service, {ram.name}!")
    print("="*60)
    print("\nYou are a delivery person in Rampur.")
    print("Complete deliveries, explore the town, learn about culture!")
    
    print(engine.show_status())
    print(engine.show_orders())
    print(engine.describe_current_location())
    
    commands = {
        "north": lambda: engine.move("north"),
        "south": lambda: engine.move("south"),
        "east": lambda: engine.move("east"),
        "west": lambda: engine.move("west"),
        "look": engine.describe_current_location,
        "map": engine.show_map_info,
        "status": engine.show_status,
        "orders": engine.show_orders,
        "pickup": engine.pickup,
        "deliver": engine.deliver,
        "help": lambda: print_help(),
        "quit": lambda: None,
    }
    
    while True:
        command = input("\n> ").strip().lower()
        
        if command == "quit":
            earnings = engine.order_manager.get_total_earnings()
            completed = engine.order_manager.get_completed_count()
            print(f"\n👋 Goodbye, {ram.name}!")
            print(f"💼 Today's Summary:")
            print(f"   📊 {completed} deliveries completed")
            print(f"   💰 ${earnings} earned")
            break
        elif command in commands:
            result = commands[command]()
            if result:
                print(result)
        else:
            print("❌ Unknown command. Type 'help' for available commands.")


def print_help():
    """Print available commands."""
    print("""
🎮 RAMPUR DELIVERY - COMMANDS:

Movement:
  north/south/east/west - Move between zones
  look                  - Describe current location
  map                   - Show zone connections

Deliveries:
  orders                - Show active delivery orders
  pickup                - Pick up item at current location
  deliver               - Complete delivery at destination

Information:
  status                - Show player status & earnings
  help                  - Show this help message
  quit                  - Exit game

💡 TIPS:
  • Each zone has multiple locations
  • Travel time varies by weather and time of day
  • Complete deliveries to earn money
  • Look around to learn about Rampur!
    """)

