"""Weather and time-of-day systems."""

import random

# Time periods and their effects
TIME_PERIODS = {
    "morning": {
        "range": (6, 10),
        "label": "🌅 Morning",
        "crowd_level": "extreme",
        "visibility": "normal",
        "traffic": "heavy",
        "hazards": ["crowds"],
    },
    "afternoon": {
        "range": (10, 16),
        "label": "☀️ Afternoon",
        "crowd_level": "normal",
        "visibility": "excellent",
        "traffic": "moderate",
        "hazards": [],
    },
    "evening": {
        "range": (16, 20),
        "label": "🌅 Evening",
        "crowd_level": "extreme",
        "visibility": "good",
        "traffic": "heavy",
        "hazards": ["crowds", "children_playing"],
    },
    "night": {
        "range": (20, 6),
        "label": "🌙 Night",
        "crowd_level": "minimal",
        "visibility": "poor",
        "traffic": "light",
        "hazards": [],
    },
}

# Weather types and effects
WEATHER_TYPES = {
    "clear": {
        "name": "Clear Sky",
        "emoji": "☀️",
        "visibility": "excellent",
        "hazards": [],
        "travel_modifier": 1.0,
        "chance": 0.5,
    },
    "light_rain": {
        "name": "Light Rain",
        "emoji": "🌧️",
        "visibility": "good",
        "hazards": [],
        "travel_modifier": 1.15,
        "chance": 0.25,
    },
    "heavy_rain": {
        "name": "Heavy Rain",
        "emoji": "⛈️",
        "visibility": "poor",
        "hazards": ["flooding"],
        "travel_modifier": 1.4,
        "chance": 0.15,
    },
    "fog": {
        "name": "Fog",
        "emoji": "🌫️",
        "visibility": "very_poor",
        "hazards": [],
        "travel_modifier": 1.25,
        "chance": 0.05,
    },
    "heatwave": {
        "name": "Heatwave",
        "emoji": "🔥",
        "visibility": "excellent",
        "hazards": [],
        "travel_modifier": 0.9,
        "chance": 0.05,
    },
}


class TimeOfDaySystem:
    """Manages time progression in game."""
    
    def __init__(self, start_hour=10):
        self.current_hour = start_hour
        self.deliveries_completed = 0
    
    def get_period(self):
        """Get current time period."""
        for period, data in TIME_PERIODS.items():
            if period == "night":
                # Night wraps around midnight
                if self.current_hour >= 20 or self.current_hour < 6:
                    return period
            else:
                start, end = data["range"]
                if start <= self.current_hour < end:
                    return period
        return "afternoon"
    
    def advance_time(self, minutes=5):
        """Advance time by minutes."""
        hours_advance = minutes / 60
        self.current_hour += hours_advance
        if self.current_hour >= 24:
            self.current_hour -= 24
    
    def get_time_string(self):
        """Get formatted time string."""
        hours = int(self.current_hour)
        minutes = int((self.current_hour % 1) * 60)
        period = self.get_period()
        period_label = TIME_PERIODS[period]["label"]
        return f"{period_label} ({hours:02d}:{minutes:02d})"
    
    def get_period_data(self):
        """Get data for current period."""
        return TIME_PERIODS[self.get_period()]


class WeatherSystem:
    """Manages weather conditions."""
    
    def __init__(self):
        self.current_weather = "clear"
        self.weather_changes_at_delivery = 0
        self.generate_weather()
    
    def generate_weather(self):
        """Generate random weather."""
        rand = random.random()
        cumulative = 0
        for weather_type, data in WEATHER_TYPES.items():
            cumulative += data["chance"]
            if rand < cumulative:
                self.current_weather = weather_type
                self.weather_changes_at_delivery = random.randint(3, 8)
                break
    
    def next_delivery(self):
        """Call after each delivery to potentially change weather."""
        self.weather_changes_at_delivery -= 1
        if self.weather_changes_at_delivery <= 0:
            self.generate_weather()
    
    def get_weather_data(self):
        """Get current weather data."""
        return WEATHER_TYPES.get(self.current_weather, WEATHER_TYPES["clear"])
    
    def get_weather_string(self):
        """Get formatted weather string."""
        data = self.get_weather_data()
        return f"{data['emoji']} {data['name']}"
    
    def get_effects(self):
        """Get current weather effects."""
        data = self.get_weather_data()
        return {
            "visibility": data["visibility"],
            "hazards": data["hazards"],
            "modifier": data["travel_modifier"],
        }


def get_time_description(time_of_day):
    """Get descriptive text for time of day."""
    descriptions = {
        "morning": "The sun is rising. Markets are waking up with activity.",
        "afternoon": "It's a pleasant afternoon. Good time for deliveries.",
        "evening": "Evening is setting in. Crowds are returning from work.",
        "night": "Night has fallen. Streets are quieter with fewer people.",
    }
    return descriptions.get(time_of_day, "")


def get_weather_description(weather):
    """Get descriptive text for weather."""
    descriptions = {
        "clear": "The sky is clear and bright.",
        "light_rain": "Light rain is falling. Umbrella might be helpful.",
        "heavy_rain": "Heavy rain! Roads may be flooded. Be careful!",
        "fog": "Dense fog reduces visibility. Drive carefully.",
        "heatwave": "It's very hot today. Stay hydrated!",
    }
    return descriptions.get(weather, "")
