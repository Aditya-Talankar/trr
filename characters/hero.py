class Hero:
    def __init__(self, name, health=100, strength=10):
        self.name = name
        self.health = health
        self.strength = strength
        self.inventory = []

    def is_alive(self):
        return self.health > 0

    def attack(self, target):
        if not self.is_alive():
            return 0
        damage = self.strength
        target.take_damage(damage)
        return damage

    def take_damage(self, amount):
        self.health = max(self.health - amount, 0)
        return self.health

    def heal(self, amount):
        if not self.is_alive():
            return self.health
        self.health += amount
        return self.health

    def add_item(self, item):
        self.inventory.append(item)

    def remove_item(self, item):
        if item in self.inventory:
            self.inventory.remove(item)
            return True
        return False

    def has_item(self, item):
        return item in self.inventory

    def describe(self):
        return {
            'name': self.name,
            'health': self.health,
            'strength': self.strength,
            'inventory': list(self.inventory),
        }

    def set_location(self, location):
        self.location = location

    def get_location(self):
        return getattr(self, 'location', None)

ram = Hero('Ram')

# print(ram.get_location())
