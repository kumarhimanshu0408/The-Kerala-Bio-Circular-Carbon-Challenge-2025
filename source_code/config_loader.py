"""
Configuration Loader Module

Dynamically loads all parameters from config.json.
No hardcoded constants allowed.
"""

import json
from typing import Dict, Any


class ConfigLoader:
    """Loads and provides access to configuration parameters."""
    
    def __init__(self, config_path: str = "config.json"):
        """
        Initialize config loader.
        
        Args:
            config_path: Path to config.json file
        """
        self.config_path = config_path
        self.config = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from JSON file."""
        with open(self.config_path, 'r') as f:
            return json.load(f)
    
    @property
    def truck_capacity(self) -> float:
        """Truck capacity in tons."""
        return self.config["logistics_constants"]["truck_capacity_tons"]
    
    @property
    def diesel_emission_factor(self) -> float:
        """Diesel emission factor in kg CO2 per km."""
        return self.config["logistics_constants"]["diesel_emission_factor_kg_co2_per_km"]
    
    @property
    def haversine_radius(self) -> float:
        """Earth radius for Haversine distance calculation in km."""
        return self.config["logistics_constants"]["haversine_earth_radius_km"]
    
    @property
    def nitrogen_content(self) -> float:
        """Nitrogen content in kg per ton of biosolid."""
        return self.config["agronomic_constants"]["nitrogen_content_kg_per_ton_biosolid"]
    
    @property
    def synthetic_n_offset_credit(self) -> float:
        """Carbon credit for synthetic N offset in kg CO2 per kg N."""
        return self.config["agronomic_constants"]["synthetic_n_offset_credit_kg_co2_per_kg_n"]
    
    @property
    def soil_carbon_gain(self) -> float:
        """Soil organic carbon gain in kg CO2 per kg biosolid."""
        return self.config["agronomic_constants"]["soil_organic_carbon_gain_kg_co2_per_kg_biosolid"]
    
    @property
    def leaching_penalty(self) -> float:
        """Leaching penalty in kg CO2 per kg excess N."""
        return self.config["agronomic_constants"]["leaching_penalty_kg_co2_per_kg_excess_n"]
    
    @property
    def application_buffer(self) -> float:
        """Application buffer percentage (e.g., 10 = 10%)."""
        return self.config["agronomic_constants"]["application_buffer_percent"]
    
    @property
    def rain_lock_threshold(self) -> float:
        """Rain lock threshold in mm."""
        return self.config["environmental_thresholds"]["rain_lock_threshold_mm"]
    
    @property
    def forecast_window(self) -> int:
        """Forecast window in days for rain-lock check."""
        return self.config["environmental_thresholds"]["forecast_window_days"]
    
    @property
    def overflow_penalty(self) -> float:
        """STP overflow penalty in kg CO2 per ton."""
        return self.config["environmental_thresholds"]["stp_overflow_penalty_kg_co2_per_ton"]
    
    @property
    def year(self) -> int:
        """Simulation year."""
        return self.config["simulation_metadata"]["year"]
