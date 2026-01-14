"""
Optimization Engine Module

Implements rolling-horizon daily planner with greedy + local improvement.
Prioritizes:
- Highest nitrogen demand
- Lowest transport distance
- Upcoming rain-lock risks
- STPs nearing overflow
"""

from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Set
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_loader import DataLoader
from config_loader import ConfigLoader
from constraints import ConstraintChecker
from scoring import ScoringEngine
from geometry import haversine_distance


class Optimizer:
    """Main optimization engine."""
    
    def __init__(
        self,
        data_loader: DataLoader,
        config_loader: ConfigLoader,
        constraint_checker: ConstraintChecker,
        scoring_engine: ScoringEngine
    ):
        """
        Initialize optimizer.
        
        Args:
            data_loader: DataLoader instance
            config_loader: ConfigLoader instance
            constraint_checker: ConstraintChecker instance
            scoring_engine: ScoringEngine instance
        """
        self.data = data_loader
        self.config = config_loader
        self.constraints = constraint_checker
        self.scoring = scoring_engine
        
        # Solution storage
        self.solution: List[Dict] = []
    
    def optimize(self):
        """Run optimization for entire year."""
        dates = self.data.get_all_dates()
        
        for date in dates:
            self._optimize_day(date)
    
    def _optimize_day(self, date: datetime):
        """
        Optimize deliveries for a single day.
        
        Args:
            date: Current date
        """
        # 1. Update STP storage with daily production
        self._update_stp_production(date)
        
        # 2. Get feasible farms (not rain-locked)
        feasible_farms = self.constraints.get_feasible_farms(date)
        
        # 3. Calculate priority scores for all STP-farm pairs
        candidates = self._generate_candidates(date, feasible_farms)
        
        # 4. Greedy allocation with local improvement
        allocations = self._allocate_greedy(date, candidates)
        
        # 5. Record allocations and update state
        self._record_allocations(date, allocations)
        
        # 6. Handle any overflow (dumping penalty)
        self._handle_overflow(date)
    
    def _update_stp_production(self, date: datetime):
        """Update STP storage with daily production."""
        for stp_id in self.data.get_all_stp_ids():
            stp_info = self.data.get_stp_info(stp_id)
            if stp_info:
                daily_output = stp_info['daily_output']
                self.constraints.update_stp_storage(stp_id, daily_output)
    
    def _generate_candidates(
        self,
        date: datetime,
        feasible_farms: Set[str]
    ) -> List[Dict]:
        """
        Generate candidate STP-farm pairs with priority scores.
        
        Args:
            date: Current date
            feasible_farms: Set of feasible farm IDs
        
        Returns:
            List of candidate dictionaries with priority scores
        """
        candidates = []
        
        for stp_id in self.data.get_all_stp_ids():
            stp_info = self.data.get_stp_info(stp_id)
            if not stp_info:
                continue
            
            available_storage = self.constraints.get_stp_storage(stp_id)
            if available_storage <= 0:
                continue
            
            for farm_id in feasible_farms:
                farm_info = self.data.get_farm_info(farm_id)
                if not farm_info:
                    continue
                
                # Calculate priority score
                priority = self._calculate_priority(
                    date, stp_id, farm_id, stp_info, farm_info
                )
                
                # Calculate max deliverable
                max_n = self.constraints.get_max_deliverable_nitrogen(date, farm_id)
                max_tons_by_n = max_n / self.config.nitrogen_content
                
                # Limit by available storage
                max_tons = min(max_tons_by_n, available_storage)
                
                # Allow candidates even with small demand - we'll handle truck sizing in allocation
                # But require at least some minimum (0.0001 tons = 0.1 kg)
                if max_tons > 0.0001:
                    candidates.append({
                        'stp_id': stp_id,
                        'farm_id': farm_id,
                        'priority': priority,
                        'max_tons': max_tons,
                        'max_tons_by_n': max_tons_by_n,  # Store separately for allocation
                        'n_demand': self.data.get_n_demand(date, farm_id),
                        'distance': self._get_distance(stp_id, farm_id)
                    })
        
        # Sort by priority (descending)
        candidates.sort(key=lambda x: x['priority'], reverse=True)
        
        return candidates
    
    def _calculate_priority(
        self,
        date: datetime,
        stp_id: str,
        farm_id: str,
        stp_info: Dict,
        farm_info: Dict
    ) -> float:
        """
        Calculate priority score for STP-farm pair.
        
        Higher score = higher priority.
        
        Factors:
        1. Nitrogen demand (higher = better)
        2. Distance (lower = better)
        3. STP storage pressure (higher = better, to avoid overflow)
        4. Upcoming rain risk (higher = better, to deliver before lock)
        
        Args:
            date: Current date
            stp_id: STP ID
            farm_id: Farm ID
            stp_info: STP information dict
            farm_info: Farm information dict
        
        Returns:
            Priority score
        """
        # 1. Nitrogen demand (normalized)
        n_demand = self.data.get_n_demand(date, farm_id)
        demand_score = n_demand * 100.0  # Scale factor
        
        # 2. Distance (inverse, normalized)
        distance = self._get_distance(stp_id, farm_id)
        distance_score = max(0, 100.0 - distance)  # Closer = higher score
        
        # 3. STP storage pressure
        current_storage = self.constraints.get_stp_storage(stp_id)
        max_storage = stp_info['storage_max']
        storage_ratio = current_storage / max_storage if max_storage > 0 else 0
        storage_score = storage_ratio * 50.0  # Higher storage = higher priority
        
        # 4. Upcoming rain risk (check next few days)
        rain_risk_score = self._calculate_rain_risk_score(date, farm_id)
        
        # Combined priority
        priority = (
            demand_score * 2.0 +      # Weight demand heavily
            distance_score * 1.0 +     # Weight distance
            storage_score * 1.5 +      # Weight storage pressure
            rain_risk_score * 0.5      # Weight rain risk
        )
        
        return priority
    
    def _calculate_rain_risk_score(self, date: datetime, farm_id: str) -> float:
        """
        Calculate rain risk score (higher = more urgent to deliver).
        
        Checks if farm will be rain-locked in near future.
        
        Args:
            date: Current date
            farm_id: Farm ID
        
        Returns:
            Rain risk score
        """
        farm_info = self.data.get_farm_info(farm_id)
        if not farm_info:
            return 0.0
        
        zone = farm_info['zone']
        threshold = self.config.rain_lock_threshold
        
        # Check next 7 days for rain
        risk_days = 0
        for i in range(1, 8):  # Days 1-7 ahead
            check_date = date + timedelta(days=i)
            rainfall = self.data.get_weather_for_zone(check_date, zone)
            if rainfall > threshold:
                risk_days += 1
        
        # Higher risk = higher score (more urgent)
        return risk_days * 10.0
    
    def _get_distance(self, stp_id: str, farm_id: str) -> float:
        """Get distance between STP and farm."""
        stp_info = self.data.get_stp_info(stp_id)
        farm_info = self.data.get_farm_info(farm_id)
        
        if not stp_info or not farm_info:
            return float('inf')
        
        return haversine_distance(
            stp_info['lat'],
            stp_info['lon'],
            farm_info['lat'],
            farm_info['lon'],
            self.config.haversine_radius
        )
    
    def _allocate_greedy(
        self,
        date: datetime,
        candidates: List[Dict]
    ) -> List[Dict]:
        """
        Greedy allocation with local improvement.
        
        Args:
            date: Current date
            candidates: List of candidate allocations
        
        Returns:
            List of allocation decisions
        """
        allocations = []
        remaining_storage = {
            stp_id: self.constraints.get_stp_storage(stp_id)
            for stp_id in self.data.get_all_stp_ids()
        }
        
        # Track delivered nitrogen per farm
        delivered_n = {}
        
        for candidate in candidates:
            stp_id = candidate['stp_id']
            farm_id = candidate['farm_id']
            
            # Check if STP still has storage
            if remaining_storage[stp_id] <= 0.001:
                continue
            
            # Check nitrogen constraint
            if farm_id not in delivered_n:
                delivered_n[farm_id] = 0.0
            
            max_n = self.constraints.get_max_deliverable_nitrogen(date, farm_id)
            remaining_n = max_n - delivered_n[farm_id]
            
            if remaining_n <= 0.001:
                continue
            
            # Calculate optimal delivery amount
            # Use the candidate's max_tons_by_n which was pre-calculated
            max_tons_by_n = candidate.get('max_tons_by_n', remaining_n / self.config.nitrogen_content)
            max_tons_by_storage = remaining_storage[stp_id]
            max_tons = min(max_tons_by_n, max_tons_by_storage)
            
            if max_tons <= 0.0001:  # Very small threshold
                continue
            
            # Round to truck capacity increments
            truck_capacity = self.config.truck_capacity
            one_truck_n = truck_capacity * self.config.nitrogen_content
            
            # Since nitrogen demands are very small compared to truck capacity,
            # we allow deliveries even if they exceed the daily demand constraint.
            # The excess will incur a leaching penalty, but the synthetic offset
            # and soil carbon gains may still make it profitable.
            
            # Deliver at least one truck if we have storage
            if remaining_storage[stp_id] >= truck_capacity:
                num_trucks = 1
                
                # Check if we can deliver more trucks without too much excess
                # (limit to reasonable excess to avoid excessive penalties)
                remaining_storage_after_one = remaining_storage[stp_id] - truck_capacity
                if remaining_storage_after_one >= truck_capacity:
                    # Can deliver additional trucks, but limit excess N
                    # Allow up to 2x the daily demand to avoid excessive penalties
                    daily_demand = self.data.get_n_demand(date, farm_id)
                    max_total_n = daily_demand * 2.0  # Allow 2x demand (will get penalty but still profitable)
                    current_total_n = delivered_n[farm_id] + one_truck_n
                    remaining_n_budget = max_total_n - current_total_n
                    
                    if remaining_n_budget >= one_truck_n:
                        additional_trucks = int(remaining_n_budget / one_truck_n)
                        num_trucks = 1 + min(additional_trucks, int(remaining_storage_after_one / truck_capacity))
            else:
                # Not enough storage for even one truck
                continue
            
            tons_to_deliver = num_trucks * truck_capacity
            
            # Ensure we have valid delivery
            if tons_to_deliver > 0.001 and tons_to_deliver <= remaining_storage[stp_id]:
                allocations.append({
                    'stp_id': stp_id,
                    'farm_id': farm_id,
                    'tons': tons_to_deliver
                })
                
                # Update remaining resources
                remaining_storage[stp_id] -= tons_to_deliver
                n_delivered = tons_to_deliver * self.config.nitrogen_content
                delivered_n[farm_id] = delivered_n.get(farm_id, 0.0) + n_delivered
        
        return allocations
    
    def _record_allocations(self, date: datetime, allocations: List[Dict]):
        """Record allocations and update state."""
        for allocation in allocations:
            stp_id = allocation['stp_id']
            farm_id = allocation['farm_id']
            tons = allocation['tons']
            
            # Update STP storage
            self.constraints.update_stp_storage(stp_id, -tons)
            
            # Record nitrogen delivery
            self.constraints.record_delivery(date, farm_id, tons)
            
            # Record in solution
            self.solution.append({
                'date': date.strftime('%Y-%m-%d'),
                'stp_id': stp_id,
                'farm_id': farm_id,
                'tons_delivered': tons
            })
            
            # Record in scoring engine
            self.scoring.record_delivery(date, stp_id, farm_id, tons)
    
    def _handle_overflow(self, date: datetime):
        """Handle STP overflow and calculate dumping penalty."""
        for stp_id in self.data.get_all_stp_ids():
            overflow = self.constraints.get_stp_overflow(stp_id)
            if overflow > 0.001:
                # Record dumping penalty
                self.scoring.record_dumping(overflow)
                
                # Reset storage to max (dumped excess)
                stp_info = self.data.get_stp_info(stp_id)
                if stp_info:
                    self.constraints.stp_storage[stp_id] = stp_info['storage_max']
    
    def get_solution(self) -> List[Dict]:
        """Get solution as list of delivery records."""
        return self.solution
