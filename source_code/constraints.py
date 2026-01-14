"""
Constraints Module

Implements all constraint checking logic:
- Rain-lock rule
- Nitrogen safety
- STP storage limits
"""

from datetime import datetime, timedelta
from typing import Dict, Set, List
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_loader import DataLoader
from config_loader import ConfigLoader


class ConstraintChecker:
    """Checks all optimization constraints."""
    
    def __init__(self, data_loader: DataLoader, config_loader: ConfigLoader):
        """
        Initialize constraint checker.
        
        Args:
            data_loader: DataLoader instance
            config_loader: ConfigLoader instance
        """
        self.data = data_loader
        self.config = config_loader
        
        # Track delivered nitrogen per farm per day
        self.delivered_nitrogen: Dict[str, Dict[datetime, float]] = {}
        # Track STP storage levels
        self.stp_storage: Dict[str, float] = {
            stp_id: 0.0 for stp_id in self.data.get_all_stp_ids()
        }
    
    def is_rain_locked(self, date: datetime, farm_id: str) -> bool:
        """
        Check if farm is rain-locked on given date.
        
        Rain-lock: If any of the next 5 days (t to t+4) for a farm's 
        weather zone has rainfall > threshold, NO delivery on day t.
        
        Args:
            date: Delivery date
            farm_id: Farm ID
        
        Returns:
            True if rain-locked, False otherwise
        """
        farm_info = self.data.get_farm_info(farm_id)
        if not farm_info:
            return True  # Unknown farm, lock it
        
        zone = farm_info['zone']
        threshold = self.config.rain_lock_threshold
        window = self.config.forecast_window
        
        # Check next 5 days (including current day)
        for i in range(window):
            check_date = date + timedelta(days=i)
            rainfall = self.data.get_weather_for_zone(check_date, zone)
            if rainfall > threshold:
                return True
        
        return False
    
    def get_feasible_farms(self, date: datetime) -> Set[str]:
        """
        Get set of farms that are feasible for delivery on given date.
        
        Args:
            date: Delivery date
        
        Returns:
            Set of feasible farm IDs
        """
        feasible = set()
        for farm_id in self.data.get_all_farm_ids():
            if not self.is_rain_locked(date, farm_id):
                feasible.add(farm_id)
        return feasible
    
    def can_deliver_nitrogen(
        self, 
        date: datetime, 
        farm_id: str, 
        additional_n_kg: float
    ) -> bool:
        """
        Check if additional nitrogen can be delivered without exceeding limit.
        
        Nitrogen Safety: Delivered Nitrogen ≤ daily demand × 1.10
        
        Args:
            date: Delivery date
            farm_id: Farm ID
            additional_n_kg: Additional nitrogen to deliver in kg
        
        Returns:
            True if delivery is safe, False otherwise
        """
        daily_demand = self.data.get_n_demand(date, farm_id)
        max_allowed = daily_demand * (1.0 + self.config.application_buffer / 100.0)
        
        # Get current delivered nitrogen for this farm on this date
        if farm_id not in self.delivered_nitrogen:
            self.delivered_nitrogen[farm_id] = {}
        
        current_delivered = self.delivered_nitrogen[farm_id].get(date, 0.0)
        total_after = current_delivered + additional_n_kg
        
        return total_after <= max_allowed
    
    def get_max_deliverable_nitrogen(
        self, 
        date: datetime, 
        farm_id: str
    ) -> float:
        """
        Get maximum nitrogen that can be delivered to a farm on a date.
        
        Args:
            date: Delivery date
            farm_id: Farm ID
        
        Returns:
            Maximum deliverable nitrogen in kg
        """
        daily_demand = self.data.get_n_demand(date, farm_id)
        max_allowed = daily_demand * (1.0 + self.config.application_buffer / 100.0)
        
        if farm_id not in self.delivered_nitrogen:
            self.delivered_nitrogen[farm_id] = {}
        
        current_delivered = self.delivered_nitrogen[farm_id].get(date, 0.0)
        remaining = max(0.0, max_allowed - current_delivered)
        
        return remaining
    
    def get_stp_storage(self, stp_id: str) -> float:
        """Get current STP storage level."""
        return self.stp_storage.get(stp_id, 0.0)
    
    def update_stp_storage(self, stp_id: str, change_tons: float):
        """
        Update STP storage level.
        
        Args:
            stp_id: STP ID
            change_tons: Change in storage (positive for addition, negative for dispatch)
        """
        if stp_id not in self.stp_storage:
            self.stp_storage[stp_id] = 0.0
        self.stp_storage[stp_id] += change_tons
        # Ensure non-negative
        self.stp_storage[stp_id] = max(0.0, self.stp_storage[stp_id])
    
    def get_stp_available(self, stp_id: str) -> float:
        """Get available storage capacity at STP."""
        stp_info = self.data.get_stp_info(stp_id)
        if not stp_info:
            return 0.0
        current = self.get_stp_storage(stp_id)
        max_storage = stp_info['storage_max']
        return max(0.0, max_storage - current)
    
    def get_stp_overflow(self, stp_id: str) -> float:
        """
        Get overflow amount at STP (storage exceeding max capacity).
        
        Returns:
            Overflow in tons (0 if no overflow)
        """
        stp_info = self.data.get_stp_info(stp_id)
        if not stp_info:
            return 0.0
        current = self.get_stp_storage(stp_id)
        max_storage = stp_info['storage_max']
        return max(0.0, current - max_storage)
    
    def record_delivery(
        self, 
        date: datetime, 
        farm_id: str, 
        tons_delivered: float
    ):
        """
        Record a delivery to update nitrogen tracking.
        
        Args:
            date: Delivery date
            farm_id: Farm ID
            tons_delivered: Tons of biosolids delivered
        """
        n_content = self.config.nitrogen_content
        n_delivered = tons_delivered * n_content
        
        if farm_id not in self.delivered_nitrogen:
            self.delivered_nitrogen[farm_id] = {}
        
        if date not in self.delivered_nitrogen[farm_id]:
            self.delivered_nitrogen[farm_id][date] = 0.0
        
        self.delivered_nitrogen[farm_id][date] += n_delivered
    
    def reset_daily_state(self):
        """Reset daily state (called at start of each day)."""
        # Note: We keep delivered_nitrogen tracking across days
        # as it's needed for daily constraints
        pass
