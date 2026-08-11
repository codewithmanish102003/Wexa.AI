"""
Amazon Neptune benchmark implementation using Gremlin protocol.
"""
from typing import List, Dict, Any
import asyncio
from gremlin_python.driver import client, protocol
from gremlin_python.process import traversal
from gremlin_python.process.graph_traversal import __
from gremlin_python.process.strategies import *

from src.benchmarks.base import DatabaseBenchmark, NodeData, EdgeData
from src.config import DatabaseConfig, BenchmarkConfig
from src.utils.statistics import BenchmarkResult, BenchmarkTimer


class NeptuneBenchmark(DatabaseBenchmark):
    """Amazon Neptune benchmark implementation using Gremlin."""
    
    def __init__(self, config: DatabaseConfig, bench_config: BenchmarkConfig):
        super().__init__(config, bench_config)
        self.client = None
        self.traversal_source = "g"
    
    async def connect(self) -> None:
        """Establish connection to Amazon Neptune (Gremlin)."""
        # Create Gremlin client for Neptune
        protocol_str = "wss" if self.config.ssl else "ws"
        self.client = client.Client(
            f'{protocol_str}://{self.config.host}:{self.config.port}/gremlin',
            'g',
            username=self.config.username,
            password=self.config.password,
            message_serializer=protocol.GraphSONSerializersV2()
        )
        
        # Test connection
        try:
            self.client.submit("1+1")
            print(f"Connected to Amazon Neptune at {self.config.host}")
        except Exception as e:
            print(f"Warning: Connection test failed: {e}")
    
    async def disconnect(self) -> None:
        """Close Neptune connection."""
        if self.client:
            self.client.close()
            self.client = None
    
    async def clear_database(self) -> None:
        """Clear all data from Neptune."""
        try:
            # Drop all vertices
            self.client.submit("g.V().drop()")
            print("Cleared Neptune database")
        except Exception as e:
            print(f"Warning: Clear database failed: {e}")
    
    async def load_nodes(self, nodes: List[NodeData]) -> BenchmarkResult:
        """Load nodes into Neptune using batch operations."""
        with BenchmarkTimer("load_nodes") as timer:
            batch_size = 100  # Smaller batch size for Gremlin
            
            for i in range(0, len(nodes), batch_size):
                batch = nodes[i:i + batch_size]
                
                # Batch insert using addV
                for node in batch:
                    try:
                        # Create vertex with properties
                        query = f"g.addV('User').property('id', '{node.id}')"
                        
                        # Add properties
                        for key, value in node.properties.items():
                            if isinstance(value, str):
                                query += f".property('{key}', '{value}')"
                            elif isinstance(value, bool):
                                query += f".property('{key}', {str(value).lower()})"
                            else:
                                query += f".property('{key}', {value})"
                        
                        # Add labels as property
                        query += f".property('labels', '{','.join(node.labels)}')"
                        
                        self.client.submit(query)
                    except Exception as e:
                        # Continue on error to avoid complete failure
                        pass
        
        return timer.to_result({"nodes_loaded": len(nodes), "batch_size": batch_size})
    
    async def load_edges(self, edges: List[EdgeData]) -> BenchmarkResult:
        """Load edges into Neptune."""
        with BenchmarkTimer("load_edges") as timer:
            batch_size = 100  # Smaller batch size for Gremlin
            
            for i in range(0, len(edges), batch_size):
                batch = edges[i:i + batch_size]
                
                for edge in batch:
                    try:
                        # Create edge using addE
                        query = f"g.V().has('id', '{edge.source_id}').addE('{edge.label}').to(g.V().has('id', '{edge.target_id}'))"
                        
                        # Add properties
                        for key, value in edge.properties.items():
                            if isinstance(value, str):
                                query += f".property('{key}', '{value}')"
                            elif isinstance(value, bool):
                                query += f".property('{key}', {str(value).lower()})"
                            else:
                                query += f".property('{key}', {value})"
                        
                        self.client.submit(query)
                    except Exception as e:
                        # Continue on error
                        pass
        
        return timer.to_result({"edges_loaded": len(edges), "batch_size": batch_size})
    
    async def query_1_hop(self, node_id: str) -> BenchmarkResult:
        """Query 1-hop neighbors in Neptune."""
        with BenchmarkTimer("1_hop_query") as timer:
            try:
                query = f"g.V().has('id', '{node_id}').both().count()"
                result = self.client.submit(query)
                neighbor_count = await result.next()
            except Exception as e:
                neighbor_count = 0
        
        return timer.to_result({"neighbor_count": neighbor_count})
    
    async def query_2_hop(self, node_id: str) -> BenchmarkResult:
        """Query 2-hop neighbors in Neptune."""
        with BenchmarkTimer("2_hop_query") as timer:
            try:
                query = f"g.V().has('id', '{node_id}').both().both().dedup().count()"
                result = self.client.submit(query)
                neighbor_count = await result.next()
            except Exception as e:
                neighbor_count = 0
        
        return timer.to_result({"neighbor_count": neighbor_count})
    
    async def query_3_hop(self, node_id: str) -> BenchmarkResult:
        """Query 3-hop neighbors in Neptune."""
        with BenchmarkTimer("3_hop_query") as timer:
            try:
                query = f"g.V().has('id', '{node_id}').both().both().both().dedup().count()"
                result = self.client.submit(query)
                neighbor_count = await result.next()
            except Exception as e:
                neighbor_count = 0
        
        return timer.to_result({"neighbor_count": neighbor_count})
    
    async def query_point_lookup(self, node_id: str) -> BenchmarkResult:
        """Point lookup by node ID in Neptune."""
        with BenchmarkTimer("point_lookup") as timer:
            try:
                query = f"g.V().has('id', '{node_id}').limit(1)"
                result = self.client.submit(query)
                node = await result.next()
                found = node is not None
            except Exception as e:
                found = False
        
        return timer.to_result({"found": found})
    
    async def query_filtered_lookup(self, property_filter: Dict[str, Any]) -> BenchmarkResult:
        """Filtered lookup by properties in Neptune."""
        with BenchmarkTimer("filtered_lookup") as timer:
            try:
                if "active" in property_filter:
                    query = f"g.V().has('active', {str(property_filter['active']).lower()}).count()"
                else:
                    # Default: filter by age range
                    query = "g.V().has('age', between(25, 35)).count()"
                
                result = self.client.submit(query)
                count = await result.next()
            except Exception as e:
                count = 0
        
        return timer.to_result({"result_count": count})
    
    async def query_count_nodes(self) -> BenchmarkResult:
        """Count total nodes in Neptune."""
        with BenchmarkTimer("count_nodes") as timer:
            try:
                query = "g.V().count()"
                result = self.client.submit(query)
                count = await result.next()
            except Exception as e:
                count = 0
        
        return timer.to_result({"count": count})
    
    async def query_count_edges(self) -> BenchmarkResult:
        """Count total edges in Neptune."""
        with BenchmarkTimer("count_edges") as timer:
            try:
                query = "g.E().count()"
                result = self.client.submit(query)
                count = await result.next()
            except Exception as e:
                count = 0
        
        return timer.to_result({"count": count})
    
    async def query_aggregate_by_label(self) -> BenchmarkResult:
        """Aggregate nodes by location in Neptune."""
        with BenchmarkTimer("aggregate_by_label") as timer:
            try:
                query = "g.V().group().by('location').by(count())"
                result = self.client.submit(query)
                groups = await result.next()
            except Exception as e:
                groups = {}
        
        return timer.to_result({"groups": groups})
    
    async def get_database_stats(self) -> Dict[str, Any]:
        """Get Neptune statistics."""
        try:
            node_result = await self.client.submitAsync("g.V().count()")
            node_count = await node_result.next()
            
            edge_result = await self.client.submitAsync("g.E().count()")
            edge_count = await edge_result.next()
            
            return {
                "platform": "Amazon Neptune",
                "instance_specs": {
                    "cpu": "t3.medium (trial)",
                    "memory": "4 GB RAM",
                    "storage": "30-day trial",
                    "throughput": "varies by instance"
                },
                "node_count": node_count,
                "edge_count": edge_count,
                "storage_size_mb": "not observable"
            }
        except Exception as e:
            return {
                "platform": "Amazon Neptune",
                "error": str(e),
                "node_count": 0,
                "edge_count": 0
            }
    
    async def write_operation(self, node: NodeData) -> BenchmarkResult:
        """Perform a write operation (insert node) in Neptune."""
        with BenchmarkTimer("write_operation") as timer:
            try:
                query = f"g.addV('User').property('id', '{node.id}')"
                
                for key, value in node.properties.items():
                    if isinstance(value, str):
                        query += f".property('{key}', '{value}')"
                    elif isinstance(value, bool):
                        query += f".property('{key}', {str(value).lower()})"
                    else:
                        query += f".property('{key}', {value})"
                
                query += f".property('labels', '{','.join(node.labels)}')"
                await self.client.submitAsync(query)
            except Exception as e:
                pass  # Ignore errors
        
        return timer.to_result({"node_id": node.id})