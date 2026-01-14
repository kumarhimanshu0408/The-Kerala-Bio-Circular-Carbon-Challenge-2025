"""
Data Loading Module

Loads all CSV files and prepares data structures for optimization.
"""

import pandas as pd
import numpy as np
import sys
import os
from typing import Dict, Tuple
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


class DataLoader:
    """Loads and preprocesses all input data files."""
    
    def __init__(self, config_loader):
        """
        Initialize data loader.
        
        Args:
            config_loader: ConfigLoader instance
        """
        self.config = config_loader
        self.stp_data = None
        self.farm_locations = None
        self.planting_schedule = None
        self.weather_data = None
        self.n_demand_data = None
        
    def load_all_data(self):
        """Load all data files."""
        self._load_stp_registry()
        self._load_farm_locations()
        self._load_planting_schedule()
        self._load_weather_data()
        self._load_n_demand()
    
    def _load_stp_registry(self):
        """Load STP registry data."""
        self.stp_data = pd.read_csv("stp_registry.csv")
        # Remove empty rows
        self.stp_data = self.stp_data.dropna(subset=['stp_id'])
        # Convert to dict for easy access
        self.stp_dict = {
            row['stp_id']: {
                'daily_output': row['daily_output_tons'],
                'storage_max': row['storage_max_tons'],
                'lat': row['lat'],
                'lon': row['lon']
            }
            for _, row in self.stp_data.iterrows()
        }
    
    def _load_farm_locations(self):
        """Load farm locations data."""
        self.farm_locations = pd.read_csv("farm_locations.csv")
        # Convert to dict for easy access
        self.farm_dict = {
            row['farm_id']: {
                'zone': row['zone'],
                'area_ha': row['area_ha'],
                'lat': row['lat'],
                'lon': row['lon']
            }
            for _, row in self.farm_locations.iterrows()
        }
    
    def _load_planting_schedule(self):
        """Load planting schedule data."""
        self.planting_schedule = pd.read_csv("planting_schedule_2025.csv")
        # Convert dates
        self.planting_schedule['plant_date'] = pd.to_datetime(self.planting_schedule['plant_date'])
        self.planting_schedule['harvest_date'] = pd.to_datetime(self.planting_schedule['harvest_date'])
    
    def _load_weather_data(self):
        """Load weather data."""
        self.weather_data = pd.read_csv("daily_weather_2025.csv")
        self.weather_data['date'] = pd.to_datetime(self.weather_data['date'])
        # Set date as index for faster lookup
        self.weather_data.set_index('date', inplace=True)
    
    def _load_n_demand(self):
        """Load daily nitrogen demand data."""
        self.n_demand_data = pd.read_csv("daily_n_demand.csv")
        self.n_demand_data['date'] = pd.to_datetime(self.n_demand_data['date'])
        # Set date as index
        self.n_demand_data.set_index('date', inplace=True)
        # Convert farm columns to numeric, handling any string values
        for col in self.n_demand_data.columns:
            if col != 'date':
                self.n_demand_data[col] = pd.to_numeric(self.n_demand_data[col], errors='coerce').fillna(0.0)
    
    def get_stp_info(self, stp_id: str) -> Dict:
        """Get STP information."""
        return self.stp_dict.get(stp_id)
    
    def get_farm_info(self, farm_id: str) -> Dict:
        """Get farm information."""
        return self.farm_dict.get(farm_id)
    
    def get_weather_for_zone(self, date: datetime, zone: str) -> float:
        """Get rainfall for a specific zone on a specific date."""
        if date in self.weather_data.index:
            return self.weather_data.loc[date, zone]
        return 0.0
    
    def get_n_demand(self, date: datetime, farm_id: str) -> float:
        """Get nitrogen demand for a farm on a specific date."""
        if date in self.n_demand_data.index and farm_id in self.n_demand_data.columns:
            return self.n_demand_data.loc[date, farm_id]
        return 0.0
    
    def get_all_dates(self) -> list:
        """Get all dates in the simulation period."""
        dates = sorted(self.weather_data.index.tolist())
        return dates
    
    def get_all_stp_ids(self) -> list:
        """Get all STP IDs."""
        return list(self.stp_dict.keys())
    
    def get_all_farm_ids(self) -> list:
        """Get all farm IDs."""
        return list(self.farm_dict.keys())
