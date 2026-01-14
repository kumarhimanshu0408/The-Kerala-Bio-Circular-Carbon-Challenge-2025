"""
Main Execution Script

Runs the complete optimization pipeline.
"""

import sys
import os
from datetime import datetime

# Import all modules

# Add source_code directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config_loader import ConfigLoader
from data_loader import DataLoader
from constraints import ConstraintChecker
from scoring import ScoringEngine
from optimizer import Optimizer
from output_writer import OutputWriter


def main():
    """Main execution function."""
    print("=" * 80)
    print("Kerala Bio-Circular Carbon Challenge - Logistics Optimization")
    print("=" * 80)
    print()
    
    try:
        # 1. Load configuration
        print("Step 1: Loading configuration...")
        config = ConfigLoader("config.json")
        print(f"  - Year: {config.year}")
        print(f"  - Truck capacity: {config.truck_capacity} tons")
        print(f"  - Rain lock threshold: {config.rain_lock_threshold} mm")
        print()
        
        # 2. Load data
        print("Step 2: Loading data files...")
        data = DataLoader(config)
        data.load_all_data()
        print(f"  - STPs: {len(data.get_all_stp_ids())}")
        print(f"  - Farms: {len(data.get_all_farm_ids())}")
        print(f"  - Dates: {len(data.get_all_dates())}")
        print()
        
        # 3. Initialize components
        print("Step 3: Initializing optimization components...")
        constraints = ConstraintChecker(data, config)
        scoring = ScoringEngine(data, config)
        optimizer = Optimizer(data, config, constraints, scoring)
        output_writer = OutputWriter(scoring)
        print("  - Components initialized")
        print()
        
        # 4. Run optimization
        print("Step 4: Running optimization...")
        print("  This may take a few minutes...")
        start_time = datetime.now()
        optimizer.optimize()
        end_time = datetime.now()
        elapsed = (end_time - start_time).total_seconds()
        print(f"  - Optimization completed in {elapsed:.2f} seconds")
        print()
        
        # 5. Get solution
        print("Step 5: Generating output files...")
        solution = optimizer.get_solution()
        print(f"  - Total deliveries: {len(solution)}")
        
        # 6. Write outputs
        output_writer.write_solution(solution, "solution.csv")
        output_writer.write_summary("summary_metrics.json")
        print()
        
        # 7. Final summary
        print("=" * 80)
        print("OPTIMIZATION COMPLETE")
        print("=" * 80)
        summary = scoring.get_summary()
        print(f"Net Carbon Credit Score: {summary['net_carbon_credit_kg_co2']:,.2f} kg CO2 eq")
        print(f"Synthetic N Offset:     {summary['total_synthetic_offset_kg_co2']:,.2f} kg CO2 eq")
        print(f"Soil Carbon Gain:        {summary['total_soil_carbon_kg_co2']:,.2f} kg CO2 eq")
        print(f"Transport Emissions:     {summary['total_transport_emissions_kg_co2']:,.2f} kg CO2 eq")
        print(f"Leaching Penalty:        {summary['total_leaching_penalty_kg_co2']:,.2f} kg CO2 eq")
        print(f"Dumping Penalty:         {summary['total_dumping_penalty_kg_co2']:,.2f} kg CO2 eq")
        print("=" * 80)
        
        return 0
        
    except Exception as e:
        print(f"\nERROR: {str(e)}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
