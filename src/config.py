"""
Configuration management for graph database benchmarking suite.
"""
import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class DatabaseConfig:
    """Configuration for a database connection."""
    name: str
    host: str
    port: int
    username: str
    password: str
    database: Optional[str] = None
    ssl: bool = True
    protocol: str = "bolt"  # bolt, gremlin, http
    
    @classmethod
    def from_env(cls, prefix: str) -> 'DatabaseConfig':
        """Create config from environment variables with given prefix."""
        return cls(
            name=os.getenv(f"{prefix}_NAME", prefix.lower()),
            host=os.getenv(f"{prefix}_HOST", "localhost"),
            port=int(os.getenv(f"{prefix}_PORT", "7687")),
            username=os.getenv(f"{prefix}_USERNAME", ""),
            password=os.getenv(f"{prefix}_PASSWORD", ""),
            database=os.getenv(f"{prefix}_DATABASE"),
            ssl=os.getenv(f"{prefix}_SSL", "true").lower() == "true",
            protocol=os.getenv(f"{prefix}_PROTOCOL", "bolt")
        )


@dataclass
class BenchmarkConfig:
    """Configuration for benchmark execution."""
    iterations: int = 100
    warmup_iterations: int = 10
    concurrent_clients: int = 10
    max_connections: int = 50
    timeout_seconds: int = 30
    random_seed: int = 42
    
    @classmethod
    def from_env(cls) -> 'BenchmarkConfig':
        """Create config from environment variables."""
        return cls(
            iterations=int(os.getenv("BENCH_ITERATIONS", "100")),
            warmup_iterations=int(os.getenv("BENCH_WARMUP", "10")),
            concurrent_clients=int(os.getenv("BENCH_CLIENTS", "10")),
            max_connections=int(os.getenv("BENCH_MAX_CONN", "50")),
            timeout_seconds=int(os.getenv("BENCH_TIMEOUT", "30")),
            random_seed=int(os.getenv("BENCH_SEED", "42"))
        )


# Supported database platforms
SUPPORTED_DATABASES = {
    "cognodb": {
        "driver": "neo4j",
        "protocol": "bolt+s",
        "default_port": 7687
    },
    "neo4j": {
        "driver": "neo4j", 
        "protocol": "bolt+s",
        "default_port": 7687
    },
    "cosmosdb": {
        "driver": "gremlin",
        "protocol": "wss",
        "default_port": 443
    },
    "neptune": {
        "driver": "gremlin",
        "protocol": "wss", 
        "default_port": 8182
    },
    "arangodb": {
        "driver": "arango",
        "protocol": "http",
        "default_port": 8529
    }
}