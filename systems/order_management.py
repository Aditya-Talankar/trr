"""Delivery orders and order management system."""

import random
from town.map_data import get_all_locations_in_zone, LOCATIONS


class Order:
    """Represents a delivery order."""
    
    def __init__(self, order_id, item, pickup_location, delivery_location, description, reward=50):
        self.order_id = order_id
        self.item = item
        self.pickup_location = pickup_location
        self.delivery_location = delivery_location
        self.description = description
        self.status = "pending"  # pending, picked_up, completed
        self.reward = reward
        self.time_created = None
        self.time_pickup = None
        self.time_completed = None
    
    def __str__(self):
        loc_names = []
        if self.pickup_location in LOCATIONS:
            loc_names.append(LOCATIONS[self.pickup_location]["name"])
        else:
            loc_names.append(self.pickup_location)
        
        if self.delivery_location in LOCATIONS:
            loc_names.append(LOCATIONS[self.delivery_location]["name"])
        else:
            loc_names.append(self.delivery_location)
        
        return f"Order #{self.order_id}: {self.item}\n  Pickup: {loc_names[0]}\n  Delivery: {loc_names[1]}"


class OrderManager:
    """Manages all delivery orders and rewards."""
    
    def __init__(self):
        self.all_orders = self._create_orders()
        self.active_orders = []
        self.completed_orders = []
        self.current_order = None
        self.current_order_id = 0
        self.total_earnings = 0
        self.total_deliveries = 0
    
    def _create_orders(self):
        """Create all available orders from actual map locations."""
        orders = []
        order_id = 1
        
        # Create diverse order combinations from available locations
        pickup_locations = [loc for loc in LOCATIONS.values() if "pickup" in loc["type"]]
        delivery_locations = [loc for loc in LOCATIONS.values() if "delivery" in loc["type"]]
        
        # Generate 20+ diverse orders
        for _ in range(25):
            if not pickup_locations or not delivery_locations:
                break
            
            pickup = random.choice(pickup_locations)
            delivery = random.choice(delivery_locations)
            
            # Avoid same location
            if pickup["name"] == delivery["name"]:
                continue
            
            item = pickup.get("pickup_item", "Package")
            reward = pickup.get("base_reward", 50) + random.randint(-10, 20)
            
            description = f"Deliver {item.lower()} from {pickup['name']} to {delivery['name']}"
            
            orders.append(Order(
                order_id,
                item,
                pickup["name"],
                delivery["name"],
                description,
                reward
            ))
            order_id += 1
        
        return orders
    
    def get_initial_order(self):
        """Get the first order for Ram."""
        if self.all_orders:
            order = self.all_orders[0]
            self.active_orders.append(order)
            return order
        return None
    
    def get_random_order(self):
        """Get a random order that hasn't been assigned yet."""
        unassigned = [o for o in self.all_orders if o not in self.active_orders and o not in self.completed_orders]
        if unassigned:
            order = random.choice(unassigned)
            self.active_orders.append(order)
            return order
        return None
    
    def pickup_item(self, order):
        """Mark an order as picked up."""
        if order in self.active_orders and order.status == "pending":
            order.status = "picked_up"
            return True
        return False
    
    def complete_delivery(self, order):
        """Mark an order as completed and award earnings."""
        if order in self.active_orders and order.status == "picked_up":
            order.status = "completed"
            self.active_orders.remove(order)
            self.completed_orders.append(order)
            self.total_earnings += order.reward
            self.total_deliveries += 1
            return True
        return False
    
    def get_active_orders(self):
        """Get list of active orders."""
        return self.active_orders
    
    def get_completed_count(self):
        """Get number of completed orders."""
        return len(self.completed_orders)
    
    def get_total_earnings(self):
        """Get total earnings from completed orders."""
        return self.total_earnings
    
    def get_total_deliveries(self):
        """Get total deliveries completed."""
        return self.total_deliveries



om = OrderManager()


print(om._create_orders())
