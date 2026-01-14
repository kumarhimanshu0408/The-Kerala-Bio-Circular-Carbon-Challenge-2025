"""
Scoring Module

Implements the full carbon credit calculation logic:
- Synthetic fertilizer offset
- Soil carbon sequestration
- Transport emissions
- Nitrogen leaching penalty
- Emergency dumping penalty
"""

import math
import sys
import os
from typing import Dict, Tuple
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_loader import DataLoader
from config_loader import ConfigLoader
from geometry import haversine_distance


class ScoringEngine:
    """Calculates carbon credit scores for deliveries."""
    
    def __init__(self, data_loader: DataLoader, config_loader: ConfigLoader):
        """
        Initialize scoring engine.
        
        Args:
            data_loader: DataLoader instance
            config_loader: ConfigLoader instance
        """
        self.data = data_loader
        self.config = config_loader
        
        # Track cumulative metrics
        self.total_synthetic_offset = 0.0
        self.total_soil_carbon = 0.0
        self.total_transport_emissions = 0.0
        self.total_leaching_penalty = 0.0
        self.total_dumping_penalty = 0.0
    
    def calculate_delivery_score(
        self,
        date: datetime,
        stp_id: str,
        farm_id: str,
        tons_delivered: float
    ) -> Tuple[float, Dict[str, float]]:
        """
        Calculate carbon credit score for a single delivery.
        
        Args:
            date: Delivery date
            stp_id: STP ID
            farm_id: Farm ID
            tons_delivered: Tons of biosolids delivered
        
        Returns:
            Tuple of (net_score, breakdown_dict)
        """
        breakdown = {}
        
        # 1. Synthetic fertilizer offset credit
        n_content = self.config.nitrogen_content
        n_delivered_kg = tons_delivered * n_content
        synthetic_offset = n_delivered_kg * self.config.synthetic_n_offset_credit
        breakdown['synthetic_offset'] = synthetic_offset
        
        # 2. Soil carbon sequestration
        biosolid_kg = tons_delivered * 1000.0  # Convert tons to kg
        soil_carbon = biosolid_kg * self.config.soil_carbon_gain
        breakdown['soil_carbon'] = soil_carbon
        
        # 3. Transport emissions (negative)
        transport_emissions = self._calculate_transport_emissions(
            stp_id, farm_id, tons_delivered
        )
        breakdown['transport_emissions'] = -transport_emissions
        
        # 4. Nitrogen leaching penalty (if over-applied)
        leaching_penalty = self._calculate_leaching_penalty(
            date, farm_id, n_delivered_kg
        )
        breakdown['leaching_penalty'] = -leaching_penalty
        
        # Net score
        net_score = (
            synthetic_offset +
            soil_carbon -
            transport_emissions -
            leaching_penalty
        )
        
        return net_score, breakdown
    
    def _calculate_transport_emissions(
        self,
        stp_id: str,
        farm_id: str,
        tons_delivered: float
    ) -> float:
        """
        Calculate transport emissions for delivery.
        
        Args:
            stp_id: STP ID
            farm_id: Farm ID
            tons_delivered: Tons delivered
        
        Returns:
            Transport emissions in kg CO2
        """
        stp_info = self.data.get_stp_info(stp_id)
        farm_info = self.data.get_farm_info(farm_id)
        
        if not stp_info or not farm_info:
            return 0.0
        
        # Calculate distance
        distance_km = haversine_distance(
            stp_info['lat'],
            stp_info['lon'],
            farm_info['lat'],
            farm_info['lon'],
            self.config.haversine_radius
        )
        
        # Calculate number of truck trips needed
        truck_capacity = self.config.truck_capacity
        num_trips = int(math.ceil(tons_delivered / truck_capacity))
        
        # Round trip distance (to farm and back)
        total_distance = distance_km * 2 * num_trips
        
        # Emissions = distance * emission factor
        emissions = total_distance * self.config.diesel_emission_factor
        
        return emissions
    
    def _calculate_leaching_penalty(
        self,
        date: datetime,
        farm_id: str,
        n_delivered_kg: float
    ) -> float:
        """
        Calculate nitrogen leaching penalty if over-applied.
        
        Args:
            date: Delivery date
            farm_id: Farm ID
            n_delivered_kg: Nitrogen delivered in kg
        
        Returns:
            Leaching penalty in kg CO2
        """
        daily_demand = self.data.get_n_demand(date, farm_id)
        max_allowed = daily_demand * (1.0 + self.config.application_buffer / 100.0)
        
        excess_n = max(0.0, n_delivered_kg - max_allowed)
        penalty = excess_n * self.config.leaching_penalty
        
        return penalty
    
    def calculate_dumping_penalty(self, overflow_tons: float) -> float:
        """
        Calculate emergency dumping penalty.
        
        Args:
            overflow_tons: Tons of overflow
        
        Returns:
            Dumping penalty in kg CO2
        """
        penalty = overflow_tons * self.config.overflow_penalty
        return penalty
    
    def record_delivery(
        self,
        date: datetime,
        stp_id: str,
        farm_id: str,
        tons_delivered: float
    ):
        """
        Record a delivery and update cumulative metrics.
        
        Args:
            date: Delivery date
            stp_id: STP ID
            farm_id: Farm ID
            tons_delivered: Tons delivered
        """
        score, breakdown = self.calculate_delivery_score(
            date, stp_id, farm_id, tons_delivered
        )
        
        self.total_synthetic_offset += breakdown['synthetic_offset']
        self.total_soil_carbon += breakdown['soil_carbon']
        self.total_transport_emissions += breakdown['transport_emissions']
        self.total_leaching_penalty += breakdown['leaching_penalty']
    
    def record_dumping(self, overflow_tons: float):
        """
        Record dumping penalty.
        
        Args:
            overflow_tons: Tons dumped
        """
        penalty = self.calculate_dumping_penalty(overflow_tons)
        self.total_dumping_penalty += penalty
    
    def get_net_score(self) -> float:
        """Get total net carbon credit score."""
        return (
            self.total_synthetic_offset +
            self.total_soil_carbon +
            self.total_transport_emissions -
            self.total_leaching_penalty -
            self.total_dumping_penalty
        )
    
    def get_summary(self) -> Dict[str, float]:
        """Get summary of all metrics."""
        return {
            'total_synthetic_offset_kg_co2': self.total_synthetic_offset,
            'total_soil_carbon_kg_co2': self.total_soil_carbon,
            'total_transport_emissions_kg_co2': abs(self.total_transport_emissions),
            'total_leaching_penalty_kg_co2': self.total_leaching_penalty,
            'total_dumping_penalty_kg_co2': self.total_dumping_penalty,
            'net_carbon_credit_kg_co2': self.get_net_score()
        }


import math
