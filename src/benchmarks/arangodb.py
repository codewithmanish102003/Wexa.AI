"""
ArangoDB Cloud benchmark implementation using python-arango driver.
"""
from typing import List, Dict, Any
import asyncio
import arango

from src.benchmarks.base import DatabaseBenchmark, NodeData, EdgeData
from src.config import DatabaseConfig, BenchmarkConfig
from src.utils.statistics import BenchmarkResult, BenchmarkTimer


class ArangoDBBenchmark(DatabaseBenchmark):
    """ArangoDB Cloud benchmark implementation."""
    
    def __init__(self, config: DatabaseConfig, bench_config: BenchmarkConfig):
        super().__init__(config, bench_config)
        self.client: AsyncArangoClient = None
        self.db = None
        self.nodes_collection = "nodes"
        self.edges_collection = "edges"
    
    async def connect(self) -> None:
        """Establish connection to ArangoDB Cloud."""
        protocol = "https" if self.config.ssl else "http"
        url = f"{protocol}://{self.config.host}:{self.config.port}"
        
        # Use synchronous client with async wrapper
        self.client = arango.ArangoClient(hosts=url)
        
        # Connect to the system database first
        sys_db = self.client.db("_system", username=self.config.username, password=self.config.password)
        
        # Create benchmark database if it doesn't exist
        if not sys_db.has_database("benchmark"):
            sys_db.create_database("benchmark")
        
        # Connect to the benchmark database
        self.db = self.client.db("benchmark", username=self.config.username, password=self.config.password)
        
        print(f"Connected to ArangoDB Cloud at {url}")
    
    async def disconnect(self) -> None:
        """Close ArangoDB Cloud connection."""
        if self.client:
            self.client.close()
            self.client = None
            self.db = None
    
    async def clear_database(self) -> None:
        """Clear all data from ArangoDB Cloud."""
        # Delete collections if they exist
        if self.db.has_collection(self.nodes_collection):
            self.db.collection(self.nodes_collection).truncate()
        
        if self.db.has_collection(self.edges_collection):
            self.db.collection(self.edges_collection).truncate()
        
        print("Cleared ArangoDB Cloud database")
    
    async def load_nodes(self, nodes: List[NodeData]) -> BenchmarkResult:
        """Load nodes into ArangoDB Cloud using batch operations."""
        with BenchmarkTimer("load_nodes") as timer:
            # Create nodes collection if it doesn't exist
            if not self.db.has_collection(self.nodes_collection):
                self.db.create_collection(self.nodes_collection)
            
            nodes_collection = self.db.collection(self.nodes_collection)
            
            # Batch insert nodes
            batch_size = 1000
            for i in range(0, len(nodes), batch_size):
                batch = nodes[i:i + batch_size]
                
                # Convert to ArangoDB format
                arango_nodes = []
                for node in batch:
                    arango_node = {
                        "_key": node.id,
                        **node.properties,
                        "labels": node.labels
                    }
                    arango_nodes.append(arango_node)
                
                nodes_collection.insert_many(arango_nodes)
        
        return timer.to_result({"nodes_loaded": len(nodes), "batch_size": batch_size})
    
    async def load_edges(self, edges: List[EdgeData]) -> BenchmarkResult:
        """Load edges into ArangoDB Cloud."""
        with BenchmarkTimer("load_edges") as timer:
            # Create edges collection if it doesn't exist
            if not self.db.has_collection(self.edges_collection):
                self.db.create_collection(self.edges_collection, edge=True)
            
            edges_collection = self.db.collection(self.edges_collection)
            
            # Batch insert edges
            batch_size = 1000
            for i in range(0, len(edges), batch_size):
                batch = edges[i:i + batch_size]
                
                # Convert to ArangoDB format
                arango_edges = []
                for edge in batch:
                    arango_edge = {
                        "_key": edge.id,
                        "_from": f"{self.nodes_collection}/{edge.source_id}",
                        "_to": f"{self.nodes_collection}/{edge.target_id}",
                        "label": edge.label,
                        **edge.properties
                    }
                    arango_edges.append(arango_edge)
                
                edges_collection.insert_many(arango_edges)
        
        return timer.to_result({"edges_loaded": len(edges), "batch_size": batch_size})
    
    async def query_1_hop(self, node_id: str) -> BenchmarkResult:
        """Query 1-hop neighbors in ArangoDB Cloud."""
        with BenchmarkTimer("1_hop_query") as timer:
            # Since we may not have a named graph, use edge collection directly
            aql_direct = """
            FOR v, e IN 1 OUTBOUND @nodes_collection/@node_id @edges_collection
            COLLECT WITH COUNT INTO neighbor_count
            RETURN neighbor_count
            """
            
            try:
                cursor = self.db.aql.execute(
                    aql_direct,
                    bind_vars={
                        "nodes_collection": self.nodes_collection,
                        "node_id": node_id,
                        "edges_collection": self.edges_collection
                    }
                )
                result = cursor.next()
                neighbor_count = result if result else 0
            except:
                neighbor_count = 0
        
        return timer.to_result({"neighbor_count": neighbor_count})
    
    async def query_2_hop(self, node_id: str) -> BenchmarkResult:
        """Query 2-hop neighbors in ArangoDB Cloud."""
        with BenchmarkTimer("2_hop_query") as timer:
            aql = """
            FOR v, e IN 2 OUTBOUND @nodes_collection/@node_id @edges_collection
            COLLECT WITH COUNT INTO neighbor_count
            RETURN neighbor_count
            """
            
            try:
                cursor = self.db.aql.execute(
                    aql,
                    bind_vars={
                        "nodes_collection": self.nodes_collection,
                        "node_id": node_id,
                        "edges_collection": self.edges_collection
                    }
                )
                result = cursor.next()
                neighbor_count = result if result else 0
            except:
                neighbor_count = 0
        
        return timer.to_result({"neighbor_count": neighbor_count})
    
    async def query_3_hop(self, node_id: str) -> BenchmarkResult:
        """Query 3-hop neighbors in ArangoDB Cloud."""
        with BenchmarkTimer("3_hop_query") as timer:
            aql = """
            FOR v, e IN 3 OUTBOUND @nodes_collection/@node_id @edges_collection
            COLLECT WITH COUNT INTO neighbor_count
            RETURN neighbor_count
            """
            
            try:
                cursor = self.db.aql.execute(
                    aql,
                    bind_vars={
                        "nodes_collection": self.nodes_collection,
                        "node_id": node_id,
                        "edges_collection": self.edges_collection
                    }
                )
                result = cursor.next()
                neighbor_count = result if result else 0
            except:
                neighbor_count = 0
        
        return timer.to_result({"neighbor_count": neighbor_count})
    
    async def query_point_lookup(self, node_id: str) -> BenchmarkResult:
        """Point lookup by node ID in ArangoDB Cloud."""
        with BenchmarkTimer("point_lookup") as timer:
            try:
                node = self.db.collection(self.nodes_collection).get(node_id)
                found = node is not None
            except:
                found = False
        
        return timer.to_result({"found": found})
    
    async def query_filtered_lookup(self, property_filter: Dict[str, Any]) -> BenchmarkResult:
        """Filtered lookup by properties in ArangoDB Cloud."""
        with BenchmarkTimer("filtered_lookup") as timer:
            if "active" in property_filter:
                aql = """
                FOR doc IN @@nodes_collection
                FILTER doc.active == @active
                COLLECT WITH COUNT INTO result_count
                RETURN result_count
                """
                bind_vars = {
                    "nodes_collection": self.nodes_collection,
                    "active": property_filter["active"]
                }
            else:
                # Default: filter by age range
                aql = """
                FOR doc IN @@nodes_collection
                FILTER doc.age >= 25 AND doc.age <= 35
                COLLECT WITH COUNT INTO result_count
                RETURN result_count
                """
                bind_vars = {
                    "nodes_collection": self.nodes_collection
                }
            
            try:
                cursor = self.db.aql.execute(aql, bind_vars=bind_vars)
                result = cursor.next()
                count = result if result else 0
            except:
                count = 0
        
        return timer.to_result({"result_count": count})
    
    async def query_count_nodes(self) -> BenchmarkResult:
        """Count total nodes in ArangoDB Cloud."""
        with BenchmarkTimer("count_nodes") as timer:
            try:
                count = self.db.collection(self.nodes_collection).count()
            except:
                count = 0
        
        return timer.to_result({"count": count})
    
    async def query_count_edges(self) -> BenchmarkResult:
        """Count total edges in ArangoDB Cloud."""
        with BenchmarkTimer("count_edges") as timer:
            try:
                count = self.db.collection(self.edges_collection).count()
            except:
                count = 0
        
        return timer.to_result({"count": count})
    
    async def query_aggregate_by_label(self) -> BenchmarkResult:
        """Aggregate nodes by location in ArangoDB Cloud."""
        with BenchmarkTimer("aggregate_by_label") as timer:
            aql = """
            FOR doc IN @@nodes_collection
            COLLECT location = doc.location WITH COUNT INTO count
            RETURN {location: location, count: count}
            """
            
            try:
                cursor = self.db.aql.execute(
                    aql,
                    bind_vars={"nodes_collection": self.nodes_collection}
                )
                groups = {}
                for doc in cursor:
                    groups[doc["location"]] = doc["count"]
            except:
                groups = {}
        
        return timer.to_result({"groups": groups})
    
    async def get_database_stats(self) -> Dict[str, Any]:
        """Get ArangoDB Cloud statistics."""
        try:
            node_count = self.db.collection(self.nodes_collection).count()
            edge_count = self.db.collection(self.edges_collection).count()
            
            return {
                "platform": "ArangoDB Cloud",
                "instance_specs": {
                    "cpu": "0.5 vCPU",
                    "memory": "256 MB RAM",
                    "storage": "1 GB disk"
                },
                "node_count": node_count,
                "edge_count": edge_count,
                "storage_size_mb": "not observable"
            }
        except Exception as e:
            return {
                "platform": "ArangoDB Cloud",
                "error": str(e),
                "node_count": 0,
                "edge_count": 0
            }
    
    async def write_operation(self, node: NodeData) -> BenchmarkResult:
        """Perform a write operation (insert node) in ArangoDB Cloud."""
        with BenchmarkTimer("write_operation") as timer:
            try:
                arango_node = {
                    "_key": node.id,
                    **node.properties,
                    "labels": node.labels
                }
                self.db.collection(self.nodes_collection).insert(arango_node)
            except Exception as e:
                pass  # Ignore duplicate key errors
        
        return timer.to_result({"node_id": node.id})