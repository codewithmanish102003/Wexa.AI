"""
Base interface for database benchmarking.
"""
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Tuple, Optional
import asyncio
import random
from dataclasses import dataclass

from src.config import DatabaseConfig, BenchmarkConfig
from src.utils.statistics import BenchmarkResult, BenchmarkSummary, BenchmarkTimer


@dataclass
class NodeData:
    """Represents a graph node/vertex."""
    id: str
    labels: List[str]
    properties: Dict[str, Any]


@dataclass
class EdgeData:
    """Represents a graph edge/relationship."""
    id: str
    source_id: str
    target_id: str
    label: str
    properties: Dict[str, Any]


class DatabaseBenchmark(ABC):
    """Abstract base class for database benchmark implementations."""
    
    def __init__(self, config: DatabaseConfig, bench_config: BenchmarkConfig):
        self.config = config
        self.bench_config = bench_config
        self.connection = None
        self._node_ids = []  # Cache of loaded node IDs for random queries
        
    @abstractmethod
    async def connect(self) -> None:
        """Establish database connection."""
        pass
    
    @abstractmethod
    async def disconnect(self) -> None:
        """Close database connection."""
        pass
    
    @abstractmethod
    async def clear_database(self) -> None:
        """Clear all data from database."""
        pass
    
    @abstractmethod
    async def load_nodes(self, nodes: List[NodeData]) -> BenchmarkResult:
        """Load nodes into database and measure performance."""
        pass
    
    @abstractmethod
    async def load_edges(self, edges: List[EdgeData]) -> BenchmarkResult:
        """Load edges into database and measure performance."""
        pass
    
    @abstractmethod
    async def query_1_hop(self, node_id: str) -> BenchmarkResult:
        """Query direct neighbors (1-hop traversal)."""
        pass
    
    @abstractmethod
    async def query_2_hop(self, node_id: str) -> BenchmarkResult:
        """Query neighbors of neighbors (2-hop traversal).""" 
        pass
    
    @abstractmethod
    async def query_3_hop(self, node_id: str) -> BenchmarkResult:
        """Query 3-hop traversal."""
        pass
    
    @abstractmethod
    async def query_point_lookup(self, node_id: str) -> BenchmarkResult:
        """Look up specific node by ID."""
        pass
    
    @abstractmethod
    async def query_filtered_lookup(self, property_filter: Dict[str, Any]) -> BenchmarkResult:
        """Look up nodes by property filter."""
        pass
    
    @abstractmethod
    async def query_count_nodes(self) -> BenchmarkResult:
        """Count total nodes."""
        pass
    
    @abstractmethod
    async def query_count_edges(self) -> BenchmarkResult:
        """Count total edges."""
        pass
    
    @abstractmethod
    async def query_aggregate_by_label(self) -> BenchmarkResult:
        """Aggregate nodes by label/type."""
        pass
    
    @abstractmethod
    async def get_database_stats(self) -> Dict[str, Any]:
        """Get database statistics (storage size, memory usage, etc.)."""
        pass
    
    @abstractmethod
    async def write_operation(self, node: NodeData) -> BenchmarkResult:
        """Perform a write operation (insert/update node)."""
        pass
    
    async def warm_up(self) -> None:
        """Perform warm-up queries."""
        if not self._node_ids:
            return
            
        warmup_nodes = random.sample(
            self._node_ids, 
            min(self.bench_config.warmup_iterations, len(self._node_ids))
        )
        
        for node_id in warmup_nodes:
            try:
                await self.query_1_hop(node_id)
                await self.query_point_lookup(node_id)
            except Exception:
                pass  # Ignore warm-up errors
    
    async def benchmark_traversals(self) -> Dict[str, BenchmarkSummary]:
        """Benchmark graph traversal queries."""
        if not self._node_ids:
            raise ValueError("No nodes loaded for traversal benchmarks")
        
        results = {}
        
        # Sample random nodes for queries
        query_nodes = [
            random.choice(self._node_ids) 
            for _ in range(self.bench_config.iterations)
        ]
        
        # 1-hop traversals
        hop1_results = []
        for node_id in query_nodes:
            result = await self.query_1_hop(node_id)
            hop1_results.append(result)
        
        # 2-hop traversals
        hop2_results = []
        for node_id in query_nodes:
            result = await self.query_2_hop(node_id)
            hop2_results.append(result)
        
        # 3-hop traversals
        hop3_results = []
        for node_id in query_nodes:
            result = await self.query_3_hop(node_id)
            hop3_results.append(result)
        
        return {
            "1_hop_traversal": BenchmarkSummary.from_results("1_hop_traversal", hop1_results),
            "2_hop_traversal": BenchmarkSummary.from_results("2_hop_traversal", hop2_results),
            "3_hop_traversal": BenchmarkSummary.from_results("3_hop_traversal", hop3_results)
        }
    
    async def benchmark_lookups(self) -> Dict[str, BenchmarkSummary]:
        """Benchmark lookup queries."""
        if not self._node_ids:
            raise ValueError("No nodes loaded for lookup benchmarks")
        
        results = {}
        
        # Point lookups
        query_nodes = [
            random.choice(self._node_ids) 
            for _ in range(self.bench_config.iterations)
        ]
        
        point_lookup_results = []
        for node_id in query_nodes:
            result = await self.query_point_lookup(node_id)
            point_lookup_results.append(result)
        
        # Filtered lookups (example: nodes with specific properties)
        filtered_lookup_results = []
        for _ in range(self.bench_config.iterations):
            # Example filter - can be customized per database
            filter_dict = {"active": True}  # or age range, etc.
            result = await self.query_filtered_lookup(filter_dict)
            filtered_lookup_results.append(result)
        
        return {
            "point_lookup": BenchmarkSummary.from_results("point_lookup", point_lookup_results),
            "filtered_lookup": BenchmarkSummary.from_results("filtered_lookup", filtered_lookup_results)
        }
    
    async def benchmark_aggregations(self) -> Dict[str, BenchmarkSummary]:
        """Benchmark aggregation queries."""
        results = {}
        
        # Count queries
        count_nodes_results = []
        count_edges_results = []
        aggregate_results = []
        
        for _ in range(self.bench_config.iterations):
            count_nodes_results.append(await self.query_count_nodes())
            count_edges_results.append(await self.query_count_edges())
            aggregate_results.append(await self.query_aggregate_by_label())
        
        return {
            "count_nodes": BenchmarkSummary.from_results("count_nodes", count_nodes_results),
            "count_edges": BenchmarkSummary.from_results("count_edges", count_edges_results),
            "aggregate_by_label": BenchmarkSummary.from_results("aggregate_by_label", aggregate_results)
        }
    
    async def benchmark_mixed_workload(self, read_write_ratio: float = 0.8) -> Dict[str, BenchmarkSummary]:
        """Benchmark mixed read/write workload with concurrent clients."""
        if not self._node_ids:
            raise ValueError("No nodes loaded for mixed workload benchmarks")
        
        results = {}
        
        # Create mixed workload tasks
        async def worker():
            """Worker that performs read or write operations based on ratio."""
            import random
            for _ in range(self.bench_config.iterations // self.bench_config.concurrent_clients):
                if random.random() < read_write_ratio:
                    # Read operation
                    node_id = random.choice(self._node_ids)
                    await self.query_1_hop(node_id)
                else:
                    # Write operation - insert a new node
                    new_node = NodeData(
                        id=f"temp_{random.randint(100000, 999999)}",
                        labels=["User"],
                        properties={
                            "age": random.randint(18, 80),
                            "active": random.choice([True, False]),
                            "location": random.choice(["US", "EU", "ASIA", "Other"]),
                            "created_at": "2024-01-01"
                        }
                    )
                    await self.write_operation(new_node)
        
        # Run concurrent workers
        import time
        start_time = time.perf_counter()
        
        tasks = [worker() for _ in range(self.bench_config.concurrent_clients)]
        await asyncio.gather(*tasks, return_exceptions=True)
        
        total_time = time.perf_counter() - start_time
        total_operations = self.bench_config.iterations
        
        # Calculate throughput
        throughput_ops_sec = total_operations / total_time if total_time > 0 else 0
        
        # Create a simple result for mixed workload
        from src.utils.statistics import BenchmarkResult
        mixed_result = BenchmarkResult(
            operation="mixed_workload",
            duration_ms=total_time * 1000,
            success=True,
            metadata={
                "concurrent_clients": self.bench_config.concurrent_clients,
                "total_operations": total_operations,
                "read_write_ratio": read_write_ratio,
                "throughput_ops_sec": throughput_ops_sec
            }
        )
        
        results["mixed_workload"] = BenchmarkSummary.from_results("mixed_workload", [mixed_result])
        
        return results
    
    async def run_full_benchmark(self, nodes: List[NodeData], edges: List[EdgeData]) -> Dict[str, Any]:
        """Run complete benchmark suite."""
        try:
            await self.connect()
            await self.clear_database()
            
            # Data loading benchmarks
            load_nodes_result = await self.load_nodes(nodes)
            load_edges_result = await self.load_edges(edges)
            
            # Cache node IDs for queries
            self._node_ids = [node.id for node in nodes]
            
            # Warm up
            await self.warm_up()
            
            # Query benchmarks
            traversal_results = await self.benchmark_traversals()
            lookup_results = await self.benchmark_lookups()
            aggregation_results = await self.benchmark_aggregations()
            
            # Database statistics
            db_stats = await self.get_database_stats()
            
            return {
                "database": self.config.name,
                "data_loading": {
                    "load_nodes": load_nodes_result.duration_ms,
                    "load_edges": load_edges_result.duration_ms,
                    "nodes_per_sec": len(nodes) / (load_nodes_result.duration_ms / 1000) if load_nodes_result.success else 0,
                    "edges_per_sec": len(edges) / (load_edges_result.duration_ms / 1000) if load_edges_result.success else 0
                },
                "traversals": {k: v.to_dict() for k, v in traversal_results.items()},
                "lookups": {k: v.to_dict() for k, v in lookup_results.items()},
                "aggregations": {k: v.to_dict() for k, v in aggregation_results.items()},
                "database_stats": db_stats,
                "dataset_info": {
                    "nodes": len(nodes),
                    "edges": len(edges)
                }
            }
        
        finally:
            await self.disconnect()


class BenchmarkRunner:
    """Orchestrates benchmarks across multiple databases."""
    
    def __init__(self, bench_config: BenchmarkConfig):
        self.bench_config = bench_config
        self.databases: Dict[str, DatabaseBenchmark] = {}
    
    def add_database(self, name: str, benchmark: DatabaseBenchmark) -> None:
        """Add a database benchmark implementation."""
        self.databases[name] = benchmark
    
    async def run_all_benchmarks(self, nodes: List[NodeData], edges: List[EdgeData]) -> Dict[str, Any]:
        """Run benchmarks across all configured databases."""
        results = {}
        
        for name, db_benchmark in self.databases.items():
            print(f"Running benchmark for {name}...")
            try:
                results[name] = await db_benchmark.run_full_benchmark(nodes, edges)
                print(f"Completed benchmark for {name}")
            except Exception as e:
                print(f"Failed benchmark for {name}: {e}")
                results[name] = {
                    "error": str(e),
                    "database": name
                }
        
        return results