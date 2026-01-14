"""
Output Writer Module

Writes solution files:
- solution.csv
- summary_metrics.json
"""

import pandas as pd
import json
import sys
import os
from typing import List, Dict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scoring import ScoringEngine


class OutputWriter:
    """Writes optimization results to output files."""
    
    def __init__(self, scoring_engine: ScoringEngine):
        """
        Initialize output writer.
        
        Args:
            scoring_engine: ScoringEngine instance
        """
        self.scoring = scoring_engine
    
    def write_solution(self, solution: List[Dict], output_path: str = "solution.csv"):
        """
        Write solution to CSV file.
        
        Args:
            solution: List of delivery records
            output_path: Output file path
        """
        if not solution:
            # Create empty DataFrame with correct columns
            df = pd.DataFrame(columns=['date', 'stp_id', 'farm_id', 'tons_delivered'])
        else:
            df = pd.DataFrame(solution)
        
        # Ensure correct column order
        df = df[['date', 'stp_id', 'farm_id', 'tons_delivered']]
        
        # Sort by date, then stp_id, then farm_id
        df['date'] = pd.to_datetime(df['date'])
        df = df.sort_values(['date', 'stp_id', 'farm_id'])
        df['date'] = df['date'].dt.strftime('%Y-%m-%d')
        
        # Write to CSV
        df.to_csv(output_path, index=False)
        print(f"Solution written to {output_path}")
        print(f"Total deliveries: {len(df)}")
    
    def write_summary(self, output_path: str = "summary_metrics.json"):
        """
        Write summary metrics to JSON file.
        
        Args:
            output_path: Output file path
        """
        summary = self.scoring.get_summary()
        
        # Add additional statistics
        summary['total_deliveries'] = len(self.scoring.total_synthetic_offset) if hasattr(self.scoring, 'solution') else 0
        
        with open(output_path, 'w') as f:
            json.dump(summary, f, indent=2)
        
        print(f"Summary metrics written to {output_path}")
        print(f"Net Carbon Credit Score: {summary['net_carbon_credit_kg_co2']:.2f} kg CO2 eq")
