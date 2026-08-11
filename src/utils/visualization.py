"""
Visualization utilities for benchmark results.
"""
import json
import os
from typing import Dict, Any, List
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
import numpy as np


class BenchmarkVisualizer:
    """Create visualizations for benchmark results."""
    
    def __init__(self, results: Dict[str, Any], output_dir: str = "results"):
        self.results = results
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
        
        # Set style
        sns.set_style("whitegrid")
        plt.rcParams['figure.figsize'] = (12, 8)
        plt.rcParams['font.size'] = 10
    
    def extract_comparison_data(self, metric_category: str, metric_name: str) -> Dict[str, float]:
        """Extract specific metric data for comparison across databases."""
        data = {}
        
        for db_name, db_results in self.results.items():
            if db_name.startswith('_'):
                continue
            
            if "error" in db_results:
                data[db_name] = None
                continue
            
            try:
                # Navigate to the specific metric
                if metric_category in db_results:
                    if metric_name in db_results[metric_category]:
                        # For latencies, use p95
                        if "p95_ms" in db_results[metric_category][metric_name]:
                            data[db_name] = db_results[metric_category][metric_name]["p95_ms"]
                        elif "mean_ms" in db_results[metric_category][metric_name]:
                            data[db_name] = db_results[metric_category][metric_name]["mean_ms"]
                        elif isinstance(db_results[metric_category][metric_name], (int, float)):
                            data[db_name] = db_results[metric_category][metric_name]
                        else:
                            data[db_name] = None
                    else:
                        data[db_name] = None
                else:
                    data[db_name] = None
            except (KeyError, TypeError):
                data[db_name] = None
        
        return data
    
    def create_traversal_comparison_chart(self):
        """Create comparison chart for traversal latencies."""
        fig, axes = plt.subplots(1, 3, figsize=(15, 5))
        
        hop_metrics = ["1_hop_traversal", "2_hop_traversal", "3_hop_traversal"]
        titles = ["1-Hop Traversal", "2-Hop Traversal", "3-Hop Traversal"]
        
        for ax, metric, title in zip(axes, hop_metrics, titles):
            data = self.extract_comparison_data("traversals", metric)
            
            # Filter out None values
            valid_data = {k: v for k, v in data.items() if v is not None}
            
            if valid_data:
                databases = list(valid_data.keys())
                values = list(valid_data.values())
                
                bars = ax.bar(databases, values, color='steelblue', alpha=0.8)
                ax.set_ylabel('Latency (ms)')
                ax.set_title(title)
                ax.set_xticklabels(databases, rotation=45, ha='right')
                
                # Add value labels on bars
                for bar in bars:
                    height = bar.get_height()
                    ax.text(bar.get_x() + bar.get_width()/2., height,
                           f'{height:.1f}',
                           ha='center', va='bottom', fontsize=8)
            else:
                ax.text(0.5, 0.5, 'No data available', 
                       ha='center', va='center', transform=ax.transAxes)
        
        plt.tight_layout()
        output_path = os.path.join(self.output_dir, "traversal_comparison.png")
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        plt.close()
        
        print(f"Saved traversal comparison chart to {output_path}")
    
    def create_data_loading_chart(self):
        """Create comparison chart for data loading performance."""
        fig, axes = plt.subplots(1, 2, figsize=(14, 5))
        
        # Nodes per second
        nodes_data = {}
        edges_data = {}
        
        for db_name, db_results in self.results.items():
            if db_name.startswith('_') or "error" in db_results:
                continue
            
            try:
                loading = db_results.get("data_loading", {})
                nodes_data[db_name] = loading.get("nodes_per_sec", 0)
                edges_data[db_name] = loading.get("edges_per_sec", 0)
            except (KeyError, TypeError):
                pass
        
        # Nodes per second chart
        if nodes_data:
            databases = list(nodes_data.keys())
            values = list(nodes_data.values())
            
            bars = axes[0].bar(databases, values, color='forestgreen', alpha=0.8)
            axes[0].set_ylabel('Throughput (nodes/sec)')
            axes[0].set_title('Data Loading: Nodes')
            axes[0].set_xticklabels(databases, rotation=45, ha='right')
            
            for bar in bars:
                height = bar.get_height()
                axes[0].text(bar.get_x() + bar.get_width()/2., height,
                           f'{height:.0f}',
                           ha='center', va='bottom', fontsize=8)
        
        # Edges per second chart
        if edges_data:
            databases = list(edges_data.keys())
            values = list(edges_data.values())
            
            bars = axes[1].bar(databases, values, color='darkorange', alpha=0.8)
            axes[1].set_ylabel('Throughput (edges/sec)')
            axes[1].set_title('Data Loading: Edges')
            axes[1].set_xticklabels(databases, rotation=45, ha='right')
            
            for bar in bars:
                height = bar.get_height()
                axes[1].text(bar.get_x() + bar.get_width()/2., height,
                           f'{height:.0f}',
                           ha='center', va='bottom', fontsize=8)
        
        plt.tight_layout()
        output_path = os.path.join(self.output_dir, "data_loading_comparison.png")
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        plt.close()
        
        print(f"Saved data loading comparison chart to {output_path}")
    
    def create_lookup_comparison_chart(self):
        """Create comparison chart for lookup performance."""
        fig, axes = plt.subplots(1, 2, figsize=(14, 5))
        
        lookup_metrics = ["point_lookup", "filtered_lookup"]
        titles = ["Point Lookup", "Filtered Lookup"]
        
        for ax, metric, title in zip(axes, lookup_metrics, titles):
            data = self.extract_comparison_data("lookups", metric)
            
            valid_data = {k: v for k, v in data.items() if v is not None}
            
            if valid_data:
                databases = list(valid_data.keys())
                values = list(valid_data.values())
                
                bars = ax.bar(databases, values, color='royalblue', alpha=0.8)
                ax.set_ylabel('Latency (ms)')
                ax.set_title(title)
                ax.set_xticklabels(databases, rotation=45, ha='right')
                
                for bar in bars:
                    height = bar.get_height()
                    ax.text(bar.get_x() + bar.get_width()/2., height,
                           f'{height:.2f}',
                           ha='center', va='bottom', fontsize=8)
            else:
                ax.text(0.5, 0.5, 'No data available', 
                       ha='center', va='center', transform=ax.transAxes)
        
        plt.tight_layout()
        output_path = os.path.join(self.output_dir, "lookup_comparison.png")
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        plt.close()
        
        print(f"Saved lookup comparison chart to {output_path}")
    
    def create_aggregation_comparison_chart(self):
        """Create comparison chart for aggregation performance."""
        fig, axes = plt.subplots(1, 3, figsize=(15, 5))
        
        agg_metrics = ["count_nodes", "count_edges", "aggregate_by_label"]
        titles = ["Count Nodes", "Count Edges", "Aggregate by Label"]
        
        for ax, metric, title in zip(axes, agg_metrics, titles):
            data = self.extract_comparison_data("aggregations", metric)
            
            valid_data = {k: v for k, v in data.items() if v is not None}
            
            if valid_data:
                databases = list(valid_data.keys())
                values = list(valid_data.values())
                
                bars = ax.bar(databases, values, color='purple', alpha=0.8)
                ax.set_ylabel('Latency (ms)')
                ax.set_title(title)
                ax.set_xticklabels(databases, rotation=45, ha='right')
                
                for bar in bars:
                    height = bar.get_height()
                    ax.text(bar.get_x() + bar.get_width()/2., height,
                           f'{height:.2f}',
                           ha='center', va='bottom', fontsize=8)
            else:
                ax.text(0.5, 0.5, 'No data available', 
                       ha='center', va='center', transform=ax.transAxes)
        
        plt.tight_layout()
        output_path = os.path.join(self.output_dir, "aggregation_comparison.png")
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        plt.close()
        
        print(f"Saved aggregation comparison chart to {output_path}")
    
    def create_overall_performance_radar(self):
        """Create radar chart for overall performance comparison."""
        # Normalize metrics for radar chart
        databases = []
        metrics_data = {}
        
        # Define metrics to include (lower is better for latencies, higher for throughput)
        metric_configs = {
            "1_hop_p95": {"category": "traversals", "metric": "1_hop_traversal", "field": "p95_ms", "direction": "lower"},
            "2_hop_p95": {"category": "traversals", "metric": "2_hop_traversal", "field": "p95_ms", "direction": "lower"},
            "point_lookup_p95": {"category": "lookups", "metric": "point_lookup", "field": "p95_ms", "direction": "lower"},
            "nodes_per_sec": {"category": "data_loading", "metric": "nodes_per_sec", "field": None, "direction": "higher"},
            "edges_per_sec": {"category": "data_loading", "metric": "edges_per_sec", "field": None, "direction": "higher"},
        }
        
        for db_name, db_results in self.results.items():
            if db_name.startswith('_') or "error" in db_results:
                continue
            
            databases.append(db_name)
            db_metrics = {}
            
            for metric_name, config in metric_configs.items():
                try:
                    if config["category"] in db_results:
                        if config["field"]:
                            value = db_results[config["category"]][config["metric"]][config["field"]]
                        else:
                            value = db_results[config["category"]][config["metric"]]
                        db_metrics[metric_name] = value
                except (KeyError, TypeError):
                    db_metrics[metric_name] = None
            
            metrics_data[db_name] = db_metrics
        
        # Normalize values (0-1 scale)
        normalized_data = {}
        for metric_name in metric_configs.keys():
            values = [metrics_data[db][metric_name] for db in databases if metrics_data[db][metric_name] is not None]
            if values:
                min_val, max_val = min(values), max(values)
                direction = metric_configs[metric_name]["direction"]
                
                for db in databases:
                    value = metrics_data[db][metric_name]
                    if value is not None:
                        if direction == "lower":
                            # Lower is better
                            normalized = 1 - ((value - min_val) / (max_val - min_val)) if max_val > min_val else 1
                        else:
                            # Higher is better
                            normalized = (value - min_val) / (max_val - min_val) if max_val > min_val else 1
                    else:
                        normalized = 0
                    
                    if db not in normalized_data:
                        normalized_data[db] = {}
                    normalized_data[db][metric_name] = normalized
        
        # Create radar chart
        if normalized_data and databases:
            categories = list(metric_configs.keys())
            N = len(categories)
            
            angles = [n / float(N) * 2 * np.pi for n in range(N)]
            angles += angles[:1]
            
            fig, ax = plt.subplots(figsize=(10, 10), subplot_kw=dict(projection='polar'))
            
            colors = plt.cm.Set3(np.linspace(0, 1, len(databases)))
            
            for db, color in zip(databases, colors):
                values = [normalized_data[db].get(cat, 0) for cat in categories]
                values += values[:1]
                
                ax.plot(angles, values, 'o-', linewidth=2, label=db, color=color)
                ax.fill(angles, values, alpha=0.15, color=color)
            
            ax.set_xticks(angles[:-1])
            ax.set_xticklabels(categories, size=10)
            ax.set_ylim(0, 1)
            ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
            ax.set_yticklabels(['0.2', '0.4', '0.6', '0.8', '1.0'], size=8)
            ax.set_title('Overall Performance Comparison (Normalized)', size=14, pad=20)
            ax.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1))
            ax.grid(True)
            
            plt.tight_layout()
            output_path = os.path.join(self.output_dir, "overall_performance_radar.png")
            plt.savefig(output_path, dpi=300, bbox_inches='tight')
            plt.close()
            
            print(f"Saved overall performance radar chart to {output_path}")
    
    def create_summary_table_image(self):
        """Create a summary table as an image."""
        # Prepare data for table
        table_data = []
        headers = ["Database", "Load Time (s)", "1-hop p95 (ms)", "2-hop p95 (ms)", "Point Lookup p95 (ms)", "Nodes/sec"]
        
        for db_name, db_results in self.results.items():
            if db_name.startswith('_'):
                continue
            
            if "error" in db_results:
                table_data.append([db_name, "ERROR", "ERROR", "ERROR", "ERROR", "ERROR"])
                continue
            
            try:
                loading = db_results.get("data_loading", {})
                traversals = db_results.get("traversals", {})
                lookups = db_results.get("lookups", {})
                
                load_time = (loading.get("load_nodes", 0) + loading.get("load_edges", 0)) / 1000
                hop1_p95 = traversals.get("1_hop_traversal", {}).get("p95_ms", 0)
                hop2_p95 = traversals.get("2_hop_traversal", {}).get("p95_ms", 0)
                lookup_p95 = lookups.get("point_lookup", {}).get("p95_ms", 0)
                nodes_per_sec = loading.get("nodes_per_sec", 0)
                
                table_data.append([
                    db_name,
                    f"{load_time:.2f}",
                    f"{hop1_p95:.2f}",
                    f"{hop2_p95:.2f}",
                    f"{lookup_p95:.2f}",
                    f"{nodes_per_sec:.0f}"
                ])
            except (KeyError, TypeError):
                table_data.append([db_name, "N/A", "N/A", "N/A", "N/A", "N/A"])
        
        # Create table
        fig, ax = plt.subplots(figsize=(12, 6))
        ax.axis('tight')
        ax.axis('off')
        
        table = ax.table(cellText=table_data, colLabels=headers, cellLoc='center', loc='center')
        table.auto_set_font_size(False)
        table.set_fontsize(10)
        table.scale(1.2, 1.5)
        
        # Style the header row
        for i in range(len(headers)):
            table[(0, i)].set_facecolor('#4CAF50')
            table[(0, i)].set_text_props(weight='bold', color='white')
        
        # Color alternate rows
        for i in range(1, len(table_data) + 1):
            for j in range(len(headers)):
                if i % 2 == 0:
                    table[(i, j)].set_facecolor('#f2f2f2')
        
        plt.title('Benchmark Results Summary', fontsize=14, fontweight='bold', pad=20)
        
        output_path = os.path.join(self.output_dir, "summary_table.png")
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        plt.close()
        
        print(f"Saved summary table to {output_path}")
    
    def generate_all_visualizations(self):
        """Generate all visualization charts."""
        print("Generating benchmark visualizations...")
        
        self.create_traversal_comparison_chart()
        self.create_data_loading_chart()
        self.create_lookup_comparison_chart()
        self.create_aggregation_comparison_chart()
        self.create_overall_performance_radar()
        self.create_summary_table_image()
        
        print("All visualizations generated successfully!")


def generate_visualizations(results_file: str, output_dir: str = "results"):
    """Generate all visualizations from benchmark results file."""
    with open(results_file, 'r') as f:
        results = json.load(f)
    
    visualizer = BenchmarkVisualizer(results, output_dir)
    visualizer.generate_all_visualizations()


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        results_file = sys.argv[1]
        output_dir = sys.argv[2] if len(sys.argv) > 2 else "results"
        generate_visualizations(results_file, output_dir)
    else:
        print("Usage: python visualization.py <results_file> [output_dir]")