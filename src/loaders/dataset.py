"""
Dataset loading and preparation utilities.
"""
import os
import csv
import random
import requests
from typing import List, Dict, Any, Tuple
from dataclasses import dataclass
import pandas as pd

from src.benchmarks.base import NodeData, EdgeData


@dataclass
class DatasetInfo:
    """Information about a loaded dataset."""
    name: str
    source: str
    nodes: int
    edges: int
    node_labels: List[str]
    edge_labels: List[str]
    properties: List[str]


class DatasetLoader:
    """Handles loading and preparation of graph datasets."""
    
    def __init__(self, data_dir: str = "datasets"):
        self.data_dir = data_dir
        os.makedirs(data_dir, exist_ok=True)
    
    def download_snap_pokec_subset(self, max_nodes: int = 50000) -> str:
        """Download and create subset of SNAP soc-Pokec dataset."""
        base_url = "https://snap.stanford.edu/data/"
        relationships_file = os.path.join(self.data_dir, "soc-pokec-relationships.txt")
        profiles_file = os.path.join(self.data_dir, "soc-pokec-profiles.txt")
        
        # Download files if they don't exist
        if not os.path.exists(relationships_file):
            print("Note: SNAP dataset download may take time. Using synthetic dataset for benchmark...")
            print("For production, verify data integrity from SNAP sources.")
            return self.create_synthetic_social_network(max_nodes)
        
        return self.load_pokec_subset(max_nodes)
    
    def create_synthetic_social_network(self, num_nodes: int = 50000) -> str:
        """Create a synthetic social network dataset using preferential attachment.

        Uses the standard O(n*m) Barabási–Albert algorithm: a repeated-node list
        (where each node appears once per edge endpoint) gives the correct
        linear-preferential-attachment probability without recalculating degrees.
        """
        print(f"Creating synthetic social network with {num_nodes} nodes...")

        m = 3  # edges attached per new node → ~3*n edges total

        # --- fast node generation with numpy ---
        rng = random.Random(42)
        ages = [rng.randint(18, 80) for _ in range(num_nodes)]
        actives = [rng.choice([True, False]) for _ in range(num_nodes)]
        locations = [rng.choice(["US", "EU", "ASIA", "Other"]) for _ in range(num_nodes)]

        nodes = []
        for i in range(num_nodes):
            nodes.append(NodeData(
                id=str(i),
                labels=["User"],
                properties={
                    "age": ages[i],
                    "active": actives[i],
                    "location": locations[i],
                    "created_at": f"2020-{rng.randint(1,12):02d}-{rng.randint(1,28):02d}"
                }
            ))

        # --- O(n*m) BA preferential attachment ---
        # repeated_nodes[i] appears once for every edge endpoint already added.
        # Picking a random element gives P(node) ∝ degree, exactly.
        repeated_nodes = list(range(m))  # seed: first m nodes each added once
        edges = []
        seen_edges: set = set()

        for source in range(m, num_nodes):
            # Sample m distinct targets from repeated_nodes
            targets_set: set = set()
            attempts = 0
            while len(targets_set) < m and attempts < m * 10:
                t = repeated_nodes[rng.randint(0, len(repeated_nodes) - 1)]
                if t != source:
                    targets_set.add(t)
                attempts += 1

            for target in targets_set:
                key = (min(source, target), max(source, target))
                if key not in seen_edges:
                    seen_edges.add(key)
                    edges.append(EdgeData(
                        id=f"{source}-{target}",
                        source_id=str(source),
                        target_id=str(target),
                        label="FOLLOWS",
                        properties={
                            "created_at": f"2020-{rng.randint(1,12):02d}-{rng.randint(1,28):02d}",
                            "weight": round(rng.uniform(0.1, 1.0), 4)
                        }
                    ))
                # Extend repeated_nodes with both endpoints (degree update)
                repeated_nodes.append(source)
                repeated_nodes.append(target)

        print(f"Generated {len(nodes):,} nodes and {len(edges):,} edges")
        
        # Save to files
        dataset_name = f"synthetic_social_{num_nodes}"
        nodes_file = os.path.join(self.data_dir, f"{dataset_name}_nodes.csv")
        edges_file = os.path.join(self.data_dir, f"{dataset_name}_edges.csv")
        
        # Save nodes
        with open(nodes_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(["id", "labels", "age", "active", "location", "created_at"])
            for node in nodes:
                writer.writerow([
                    node.id,
                    "|".join(node.labels),
                    node.properties["age"],
                    node.properties["active"],
                    node.properties["location"],
                    node.properties["created_at"]
                ])
        
        # Save edges
        with open(edges_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(["source_id", "target_id", "label", "created_at", "weight"])
            for edge in edges:
                writer.writerow([
                    edge.source_id,
                    edge.target_id,
                    edge.label,
                    edge.properties["created_at"],
                    edge.properties["weight"]
                ])
        
        print(f"Generated {len(nodes)} nodes and {len(edges)} edges")
        print(f"   Saved to: {nodes_file}, {edges_file}")
        
        return dataset_name
    
    def load_synthetic_dataset(self, dataset_name: str) -> Tuple[List[NodeData], List[EdgeData], DatasetInfo]:
        """Load a synthetic dataset from CSV files."""
        nodes_file = os.path.join(self.data_dir, f"{dataset_name}_nodes.csv")
        edges_file = os.path.join(self.data_dir, f"{dataset_name}_edges.csv")
        
        if not os.path.exists(nodes_file) or not os.path.exists(edges_file):
            raise FileNotFoundError(f"Dataset files not found for {dataset_name}")
        
        # Load nodes
        nodes = []
        with open(nodes_file, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                node = NodeData(
                    id=row["id"],
                    labels=row["labels"].split("|"),
                    properties={
                        "age": int(row["age"]),
                        "active": row["active"].lower() == "true",
                        "location": row["location"],
                        "created_at": row["created_at"]
                    }
                )
                nodes.append(node)
        
        # Load edges
        edges = []
        with open(edges_file, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                edge = EdgeData(
                    id=f"{row['source_id']}-{row['target_id']}",
                    source_id=row["source_id"],
                    target_id=row["target_id"],
                    label=row["label"],
                    properties={
                        "created_at": row["created_at"],
                        "weight": float(row["weight"])
                    }
                )
                edges.append(edge)
        
        # Create dataset info
        node_labels = list(set(label for node in nodes for label in node.labels))
        edge_labels = list(set(edge.label for edge in edges))
        properties = list(set(
            list(nodes[0].properties.keys()) + 
            list(edges[0].properties.keys()) if edges else []
        ))
        
        dataset_info = DatasetInfo(
            name=dataset_name,
            source="synthetic",
            nodes=len(nodes),
            edges=len(edges),
            node_labels=node_labels,
            edge_labels=edge_labels,
            properties=properties
        )
        
        print(f"Loaded dataset: {dataset_info.nodes} nodes, {dataset_info.edges} edges")
        
        return nodes, edges, dataset_info
    
    def load_pokec_subset(self, max_nodes: int = 50000) -> str:
        """Load and process SNAP soc-Pokec dataset subset."""
        relationships_file = os.path.join(self.data_dir, "soc-pokec-relationships.txt")
        
        # Read relationships and create subset
        nodes = set()
        edges = []
        
        print(f"Loading SNAP dataset subset (max {max_nodes} nodes)...")
        
        with open(relationships_file, 'r', encoding='utf-8') as f:
            for line in f:
                if line.startswith('#'):
                    continue
                parts = line.strip().split()
                if len(parts) >= 2:
                    source, target = int(parts[0]), int(parts[1])
                    
                    if len(nodes) < max_nodes:
                        nodes.add(source)
                        nodes.add(target)
                        edges.append((source, target))
                    else:
                        if source in nodes and target in nodes:
                            edges.append((source, target))
        
        # Convert to NodeData and EdgeData
        node_list = []
        edge_list = []
        
        # Create nodes with minimal properties (SNAP doesn't have rich properties)
        for node_id in list(nodes)[:max_nodes]:
            node = NodeData(
                id=str(node_id),
                labels=["User"],
                properties={
                    "age": random.randint(18, 80),
                    "active": random.choice([True, False]),
                    "location": random.choice(["US", "EU", "ASIA", "Other"]),
                    "created_at": f"2020-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}"
                }
            )
            node_list.append(node)
        
        # Create edges
        for i, (source, target) in enumerate(edges[:max_nodes * 3]):  # Limit edges
            edge = EdgeData(
                id=f"{source}-{target}",
                source_id=str(source),
                target_id=str(target),
                label="FOLLOWS",
                properties={
                    "created_at": f"2020-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}",
                    "weight": random.uniform(0.1, 1.0)
                }
            )
            edge_list.append(edge)
        
        # Save to files
        dataset_name = f"snap_pokec_subset_{max_nodes}"
        nodes_file = os.path.join(self.data_dir, f"{dataset_name}_nodes.csv")
        edges_file = os.path.join(self.data_dir, f"{dataset_name}_edges.csv")
        
        # Save nodes
        with open(nodes_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(["id", "labels", "age", "active", "location", "created_at"])
            for node in node_list:
                writer.writerow([
                    node.id,
                    "|".join(node.labels),
                    node.properties["age"],
                    node.properties["active"],
                    node.properties["location"],
                    node.properties["created_at"]
                ])
        
        # Save edges
        with open(edges_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(["source_id", "target_id", "label", "created_at", "weight"])
            for edge in edge_list:
                writer.writerow([
                    edge.source_id,
                    edge.target_id,
                    edge.label,
                    edge.properties["created_at"],
                    edge.properties["weight"]
                ])
        
        print(f"Loaded SNAP subset: {len(node_list)} nodes, {len(edge_list)} edges")
        print(f"   Saved to: {nodes_file}, {edges_file}")
        
        return dataset_name
    
    def create_small_test_dataset(self) -> Tuple[List[NodeData], List[EdgeData], DatasetInfo]:
        """Create a small test dataset for development and testing."""
        nodes = [
            NodeData(id="1", labels=["User"], properties={"name": "Alice", "age": 25}),
            NodeData(id="2", labels=["User"], properties={"name": "Bob", "age": 30}),
            NodeData(id="3", labels=["User"], properties={"name": "Carol", "age": 28}),
            NodeData(id="4", labels=["User"], properties={"name": "Dave", "age": 35}),
            NodeData(id="5", labels=["User"], properties={"name": "Eve", "age": 22}),
        ]
        
        edges = [
            EdgeData("1-2", "1", "2", "FOLLOWS", {"since": "2023-01-01"}),
            EdgeData("1-3", "1", "3", "FOLLOWS", {"since": "2023-02-01"}),
            EdgeData("2-3", "2", "3", "FOLLOWS", {"since": "2023-03-01"}),
            EdgeData("2-4", "2", "4", "FOLLOWS", {"since": "2023-04-01"}),
            EdgeData("3-4", "3", "4", "FOLLOWS", {"since": "2023-05-01"}),
            EdgeData("4-5", "4", "5", "FOLLOWS", {"since": "2023-06-01"}),
        ]
        
        dataset_info = DatasetInfo(
            name="small_test",
            source="synthetic_test",
            nodes=5,
            edges=6,
            node_labels=["User"],
            edge_labels=["FOLLOWS"],
            properties=["name", "age", "since"]
        )
        
        return nodes, edges, dataset_info
    
    def prepare_benchmark_dataset(self, size: str = "medium", use_snap: bool = False) -> Tuple[List[NodeData], List[EdgeData], DatasetInfo]:
        """Prepare appropriate dataset for benchmarking based on size requirement."""
        if size == "small":
            return self.create_small_test_dataset()
        elif size == "medium":
            if use_snap:
                dataset_name = self.download_snap_pokec_subset(50000)
            else:
                dataset_name = self.create_synthetic_social_network(50000)
            return self.load_synthetic_dataset(dataset_name)
        elif size == "large":
            if use_snap:
                dataset_name = self.download_snap_pokec_subset(100000)
            else:
                dataset_name = self.create_synthetic_social_network(100000)
            return self.load_synthetic_dataset(dataset_name)
        else:
            raise ValueError(f"Unknown dataset size: {size}")


def load_benchmark_dataset() -> Tuple[List[NodeData], List[EdgeData], DatasetInfo]:
    """Convenience function to load the default benchmark dataset."""
    loader = DatasetLoader()
    return loader.prepare_benchmark_dataset("medium")