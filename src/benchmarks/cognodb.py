"""
CognoDB Cloud benchmark implementation using Neo4j driver.
CognoDB exposes a Bolt-compatible endpoint, so the official Neo4j async driver works directly.
"""
from typing import List, Dict, Any
from neo4j import AsyncGraphDatabase, AsyncDriver

from src.benchmarks.base import DatabaseBenchmark, NodeData, EdgeData
from src.config import DatabaseConfig, BenchmarkConfig
from src.utils.statistics import BenchmarkResult, BenchmarkTimer


class CognoDBBenchmark(DatabaseBenchmark):
    """CognoDB Cloud benchmark implementation."""

    def __init__(self, config: DatabaseConfig, bench_config: BenchmarkConfig):
        super().__init__(config, bench_config)
        self.driver: AsyncDriver = None

    async def connect(self) -> None:
        """Establish connection to CognoDB Cloud."""
        uri = f"{self.config.protocol}://{self.config.host}:{self.config.port}"
        self.driver = AsyncGraphDatabase.driver(
            uri,
            auth=(self.config.username, self.config.password),
            max_connection_lifetime=3600,
            max_connection_pool_size=self.bench_config.max_connections,
            connection_timeout=30,
        )
        await self.driver.verify_connectivity()
        print(f"Connected to CognoDB at {uri}")

    async def disconnect(self) -> None:
        """Close CognoDB connection."""
        if self.driver:
            await self.driver.close()
            self.driver = None

    async def clear_database(self) -> None:
        """Clear all data from CognoDB and ensure indexes exist."""
        async with self.driver.session() as session:
            await session.run("MATCH (n) DETACH DELETE n")
            try:
                await session.run(
                    "CREATE INDEX user_id IF NOT EXISTS FOR (n:User) ON (n.id)"
                )
            except Exception:
                pass  # Index may already exist or syntax differs by version
            print("Cleared CognoDB database and ensured indexes")

    async def load_nodes(self, nodes: List[NodeData]) -> BenchmarkResult:
        """Load nodes into CognoDB using small batches (free tier: 0.5 vCPU, 256 MB)."""
        with BenchmarkTimer("load_nodes") as timer:
            async with self.driver.session() as session:
                batch_size = 50
                query = """
                UNWIND $nodes AS nodeData
                CREATE (n:User)
                SET n = nodeData.properties
                SET n.id = nodeData.id
                """
                for i in range(0, len(nodes), batch_size):
                    batch = nodes[i : i + batch_size]
                    payload = [{"id": n.id, "properties": n.properties.copy()} for n in batch]
                    await session.run(query, nodes=payload)
                    if (i // batch_size) % 20 == 0:
                        print(f"  CognoDB nodes: {min(i + batch_size, len(nodes))}/{len(nodes)}")
        return timer.to_result({"nodes_loaded": len(nodes), "batch_size": batch_size})

    async def load_edges(self, edges: List[EdgeData]) -> BenchmarkResult:
        """Load edges into CognoDB using small batches."""
        with BenchmarkTimer("load_edges") as timer:
            async with self.driver.session() as session:
                batch_size = 50
                query = """
                UNWIND $edges AS edgeData
                MATCH (src:User {id: edgeData.source_id})
                MATCH (tgt:User {id: edgeData.target_id})
                CREATE (src)-[r:FOLLOWS]->(tgt)
                SET r.weight = edgeData.weight
                SET r.created_at = edgeData.created_at
                """
                for i in range(0, len(edges), batch_size):
                    batch = edges[i : i + batch_size]
                    payload = [
                        {
                            "source_id": e.source_id,
                            "target_id": e.target_id,
                            "weight": e.properties.get("weight", 1.0),
                            "created_at": e.properties.get("created_at", ""),
                        }
                        for e in batch
                    ]
                    await session.run(query, edges=payload)
                    if (i // batch_size) % 20 == 0:
                        print(f"  CognoDB edges: {min(i + batch_size, len(edges))}/{len(edges)}")
        return timer.to_result({"edges_loaded": len(edges), "batch_size": batch_size})

    async def query_1_hop(self, node_id: str) -> BenchmarkResult:
        """1-hop traversal: direct neighbours."""
        with BenchmarkTimer("1_hop_query") as timer:
            async with self.driver.session() as session:
                result = await session.run(
                    "MATCH (n:User {id: $id})-[:FOLLOWS]-(nb) RETURN count(nb) AS cnt",
                    id=node_id,
                )
                record = await result.single()
                count = record["cnt"] if record else 0
        return timer.to_result({"neighbor_count": count})

    async def query_2_hop(self, node_id: str) -> BenchmarkResult:
        """2-hop traversal: friends-of-friends."""
        with BenchmarkTimer("2_hop_query") as timer:
            async with self.driver.session() as session:
                result = await session.run(
                    "MATCH (n:User {id: $id})-[:FOLLOWS*2]-(nb) RETURN count(DISTINCT nb) AS cnt",
                    id=node_id,
                )
                record = await result.single()
                count = record["cnt"] if record else 0
        return timer.to_result({"neighbor_count": count})

    async def query_3_hop(self, node_id: str) -> BenchmarkResult:
        """3-hop traversal."""
        with BenchmarkTimer("3_hop_query") as timer:
            async with self.driver.session() as session:
                result = await session.run(
                    "MATCH (n:User {id: $id})-[:FOLLOWS*3]-(nb) RETURN count(DISTINCT nb) AS cnt",
                    id=node_id,
                )
                record = await result.single()
                count = record["cnt"] if record else 0
        return timer.to_result({"neighbor_count": count})

    async def query_point_lookup(self, node_id: str) -> BenchmarkResult:
        """Point lookup by id property (indexed)."""
        with BenchmarkTimer("point_lookup") as timer:
            async with self.driver.session() as session:
                result = await session.run(
                    "MATCH (n:User {id: $id}) RETURN n.id, n.age, n.active",
                    id=node_id,
                )
                record = await result.single()
                found = record is not None
        return timer.to_result({"found": found})

    async def query_filtered_lookup(self, property_filter: Dict[str, Any]) -> BenchmarkResult:
        """Filtered lookup by property (active flag or age range)."""
        with BenchmarkTimer("filtered_lookup") as timer:
            async with self.driver.session() as session:
                if "active" in property_filter:
                    result = await session.run(
                        "MATCH (n:User) WHERE n.active = $active RETURN count(n) AS cnt",
                        active=property_filter["active"],
                    )
                else:
                    result = await session.run(
                        "MATCH (n:User) WHERE n.age >= 25 AND n.age <= 35 RETURN count(n) AS cnt"
                    )
                record = await result.single()
                count = record["cnt"] if record else 0
        return timer.to_result({"result_count": count})

    async def query_count_nodes(self) -> BenchmarkResult:
        """Count all User nodes."""
        with BenchmarkTimer("count_nodes") as timer:
            async with self.driver.session() as session:
                result = await session.run("MATCH (n:User) RETURN count(n) AS cnt")
                record = await result.single()
                count = record["cnt"] if record else 0
        return timer.to_result({"node_count": count})

    async def query_count_edges(self) -> BenchmarkResult:
        """Count all FOLLOWS relationships."""
        with BenchmarkTimer("count_edges") as timer:
            async with self.driver.session() as session:
                result = await session.run("MATCH ()-[r:FOLLOWS]->() RETURN count(r) AS cnt")
                record = await result.single()
                count = record["cnt"] if record else 0
        return timer.to_result({"edge_count": count})

    async def query_aggregate_by_label(self) -> BenchmarkResult:
        """Group-by aggregation: count users per location."""
        with BenchmarkTimer("aggregate_by_label") as timer:
            async with self.driver.session() as session:
                result = await session.run(
                    "MATCH (n:User) WHERE n.location IS NOT NULL "
                    "RETURN n.location AS loc, count(n) AS cnt ORDER BY cnt DESC"
                )
                records = await result.data()
                group_count = len(records)
        return timer.to_result({"aggregation_results": group_count})

    async def get_database_stats(self) -> Dict[str, Any]:
        """Retrieve node/edge counts and instance specs."""
        try:
            async with self.driver.session() as session:
                result = await session.run(
                    "MATCH (n:User) OPTIONAL MATCH ()-[r:FOLLOWS]->() "
                    "RETURN count(DISTINCT n) AS nodes, count(r) AS rels"
                )
                record = await result.single()
                return {
                    "platform": "CognoDB Cloud",
                    "nodes": record["nodes"] if record else 0,
                    "relationships": record["rels"] if record else 0,
                    "storage_size": "not observable",
                    "memory_usage": "not observable",
                    "instance_specs": {
                        "cpu": "0.5 vCPU (burstable)",
                        "memory": "256 MB RAM",
                        "storage": "1 GB disk",
                    },
                }
        except Exception as exc:
            return {
                "platform": "CognoDB Cloud",
                "error": str(exc),
                "instance_specs": {
                    "cpu": "0.5 vCPU (burstable)",
                    "memory": "256 MB RAM",
                    "storage": "1 GB disk",
                },
            }

    async def write_operation(self, node: NodeData) -> BenchmarkResult:
        """Single-node write (used in mixed workload)."""
        with BenchmarkTimer("write_operation") as timer:
            async with self.driver.session() as session:
                await session.run(
                    "CREATE (n:User) SET n = $props SET n.id = $id",
                    id=node.id,
                    props=node.properties,
                )
        return timer.to_result({"node_id": node.id})
