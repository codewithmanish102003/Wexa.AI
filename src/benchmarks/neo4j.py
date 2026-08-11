"""
Neo4j AuraDB benchmark implementation using the official Neo4j async driver.
AuraDB free instances use:
  - URI scheme: neo4j+s://
  - username == database == instance ID (e.g. "0ddad42c")
"""
from typing import List, Dict, Any
from neo4j import AsyncGraphDatabase, AsyncDriver

from src.benchmarks.base import DatabaseBenchmark, NodeData, EdgeData
from src.config import DatabaseConfig, BenchmarkConfig
from src.utils.statistics import BenchmarkResult, BenchmarkTimer


class Neo4jBenchmark(DatabaseBenchmark):
    """Neo4j AuraDB Free benchmark implementation."""

    def __init__(self, config: DatabaseConfig, bench_config: BenchmarkConfig):
        super().__init__(config, bench_config)
        self.driver: AsyncDriver = None
        # AuraDB: database name == instance ID == username
        self.database = config.database or config.username or "neo4j"

    def _uri(self) -> str:
        # Use the protocol from config (neo4j+s or bolt+s) verbatim
        return f"{self.config.protocol}://{self.config.host}:{self.config.port}"

    def _session(self):
        """Return a session scoped to the correct database."""
        return self.driver.session(database=self.database)

    async def connect(self) -> None:
        """Establish connection to Neo4j AuraDB."""
        uri = self._uri()
        self.driver = AsyncGraphDatabase.driver(
            uri,
            auth=(self.config.username, self.config.password),
            max_connection_lifetime=3600,
            max_connection_pool_size=self.bench_config.max_connections,
            connection_timeout=30,
        )
        await self.driver.verify_connectivity()
        print(f"Connected to Neo4j AuraDB at {uri} (db={self.database})")

    async def disconnect(self) -> None:
        """Close connection."""
        if self.driver:
            await self.driver.close()
            self.driver = None

    async def clear_database(self) -> None:
        """Wipe all data and ensure the id index exists."""
        async with self._session() as session:
            await session.run("MATCH (n) DETACH DELETE n")
            try:
                await session.run(
                    "CREATE INDEX user_id IF NOT EXISTS FOR (n:User) ON (n.id)"
                )
            except Exception:
                pass
            print(f"Cleared Neo4j AuraDB database '{self.database}' and ensured indexes")

    async def load_nodes(self, nodes: List[NodeData]) -> BenchmarkResult:
        """Batch-load User nodes (500 per tx — AuraDB free handles this well)."""
        with BenchmarkTimer("load_nodes") as timer:
            async with self._session() as session:
                batch_size = 500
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
        return timer.to_result({"nodes_loaded": len(nodes), "batch_size": batch_size})

    async def load_edges(self, edges: List[EdgeData]) -> BenchmarkResult:
        """Batch-load FOLLOWS relationships."""
        with BenchmarkTimer("load_edges") as timer:
            async with self._session() as session:
                batch_size = 500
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
        return timer.to_result({"edges_loaded": len(edges), "batch_size": batch_size})

    async def query_1_hop(self, node_id: str) -> BenchmarkResult:
        with BenchmarkTimer("1_hop_query") as timer:
            async with self._session() as session:
                result = await session.run(
                    "MATCH (n:User {id: $id})-[:FOLLOWS]-(nb) RETURN count(nb) AS cnt",
                    id=node_id,
                )
                record = await result.single()
                count = record["cnt"] if record else 0
        return timer.to_result({"neighbor_count": count})

    async def query_2_hop(self, node_id: str) -> BenchmarkResult:
        with BenchmarkTimer("2_hop_query") as timer:
            async with self._session() as session:
                result = await session.run(
                    "MATCH (n:User {id: $id})-[:FOLLOWS*2]-(nb) RETURN count(DISTINCT nb) AS cnt",
                    id=node_id,
                )
                record = await result.single()
                count = record["cnt"] if record else 0
        return timer.to_result({"neighbor_count": count})

    async def query_3_hop(self, node_id: str) -> BenchmarkResult:
        with BenchmarkTimer("3_hop_query") as timer:
            async with self._session() as session:
                result = await session.run(
                    "MATCH (n:User {id: $id})-[:FOLLOWS*3]-(nb) RETURN count(DISTINCT nb) AS cnt",
                    id=node_id,
                )
                record = await result.single()
                count = record["cnt"] if record else 0
        return timer.to_result({"neighbor_count": count})

    async def query_point_lookup(self, node_id: str) -> BenchmarkResult:
        with BenchmarkTimer("point_lookup") as timer:
            async with self._session() as session:
                result = await session.run(
                    "MATCH (n:User {id: $id}) RETURN n.id, n.age, n.active",
                    id=node_id,
                )
                record = await result.single()
                found = record is not None
        return timer.to_result({"found": found})

    async def query_filtered_lookup(self, property_filter: Dict[str, Any]) -> BenchmarkResult:
        with BenchmarkTimer("filtered_lookup") as timer:
            async with self._session() as session:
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
        with BenchmarkTimer("count_nodes") as timer:
            async with self._session() as session:
                result = await session.run("MATCH (n:User) RETURN count(n) AS cnt")
                record = await result.single()
                count = record["cnt"] if record else 0
        return timer.to_result({"count": count})

    async def query_count_edges(self) -> BenchmarkResult:
        with BenchmarkTimer("count_edges") as timer:
            async with self._session() as session:
                result = await session.run("MATCH ()-[r:FOLLOWS]->() RETURN count(r) AS cnt")
                record = await result.single()
                count = record["cnt"] if record else 0
        return timer.to_result({"count": count})

    async def query_aggregate_by_label(self) -> BenchmarkResult:
        with BenchmarkTimer("aggregate_by_label") as timer:
            async with self._session() as session:
                result = await session.run(
                    "MATCH (n:User) RETURN n.location AS loc, count(n) AS cnt"
                )
                records = await result.data()
                groups = {r["loc"]: r["cnt"] for r in records}
        return timer.to_result({"groups": groups})

    async def get_database_stats(self) -> Dict[str, Any]:
        try:
            async with self._session() as session:
                result = await session.run(
                    "MATCH (n:User) WITH count(n) AS nodes "
                    "MATCH ()-[r:FOLLOWS]->() RETURN nodes, count(r) AS rels"
                )
                record = await result.single()
                return {
                    "platform": "Neo4j AuraDB Free",
                    "instance_specs": {
                        "cpu": "Free tier (shared)",
                        "memory": "Free tier (shared)",
                        "storage": "200k nodes / 400k rels limit",
                    },
                    "node_count": record["nodes"] if record else 0,
                    "edge_count": record["rels"] if record else 0,
                    "storage_size_mb": "not observable",
                }
        except Exception as exc:
            return {
                "platform": "Neo4j AuraDB Free",
                "error": str(exc),
                "node_count": 0,
                "edge_count": 0,
            }

    async def write_operation(self, node: NodeData) -> BenchmarkResult:
        with BenchmarkTimer("write_operation") as timer:
            async with self._session() as session:
                await session.run(
                    "CREATE (n:User) SET n = $props SET n.id = $id",
                    id=node.id,
                    props=node.properties,
                )
        return timer.to_result({"node_id": node.id})
