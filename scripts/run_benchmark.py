#!/usr/bin/env python3
"""
Command-line interface for running graph database benchmarks.
"""
import asyncio
import json
import os
import sys
from pathlib import Path
import click
from dotenv import load_dotenv

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import DatabaseConfig, BenchmarkConfig, SUPPORTED_DATABASES
from src.loaders.dataset import DatasetLoader
from src.benchmarks.base import BenchmarkRunner
from src.benchmarks.cognodb import CognoDBBenchmark
from src.benchmarks.neo4j import Neo4jBenchmark
from src.benchmarks.arangodb import ArangoDBBenchmark
from src.benchmarks.cosmosdb import CosmosDBBenchmark
from src.benchmarks.neptune import NeptuneBenchmark
from src.utils.visualization import generate_visualizations


@click.group()
def cli():
    """Graph Database Benchmarking Suite"""
    pass


@cli.command()
@click.option('--size', default='medium', type=click.Choice(['small', 'medium', 'large']),
              help='Dataset size to generate')
@click.option('--nodes', type=int, help='Number of nodes (overrides size)')
def generate_dataset(size: str, nodes: int):
    """Generate a synthetic dataset for benchmarking."""
    loader = DatasetLoader()
    
    if nodes:
        dataset_name = loader.create_synthetic_social_network(nodes)
        print(f"Generated dataset '{dataset_name}' with {nodes} nodes")
    else:
        node_counts = {"small": 5, "medium": 50000, "large": 100000}
        dataset_name = loader.create_synthetic_social_network(node_counts[size])
        print(f"Generated {size} dataset '{dataset_name}'")


@cli.command()
@click.option('--databases', '-d', multiple=True, 
              type=click.Choice(['cognodb', 'neo4j', 'cosmosdb', 'neptune', 'arangodb']),
              help='Databases to benchmark (can specify multiple)')
@click.option('--dataset-size', default='medium', type=click.Choice(['small', 'medium', 'large']),
              help='Dataset size to use')
@click.option('--nodes', type=int, default=None,
              help='Override node count (e.g. 5000 for CognoDB free tier)')
@click.option('--iterations', default=100, type=int, help='Number of benchmark iterations')
@click.option('--output', '-o', default='results/benchmark_results.json', 
              help='Output file for results')
@click.option('--env-file', default='.env', help='Environment file with database credentials')
def run_benchmark(databases, dataset_size, nodes, iterations, output, env_file):
    """Run benchmarks against specified databases."""
    
    # Load environment variables
    if os.path.exists(env_file):
        load_dotenv(env_file)
        print(f"Loaded environment from {env_file}")
    else:
        print(f"WARNING: Environment file {env_file} not found. Using environment variables.")
    
    # Create benchmark configuration
    bench_config = BenchmarkConfig(iterations=iterations)
    
    # Initialize benchmark runner
    runner = BenchmarkRunner(bench_config)
    
    # Add databases based on selection
    if not databases:
        databases = ['cognodb']  # Default to CognoDB only
        print("No databases specified, defaulting to CognoDB only")
    
    for db_name in databases:
        if db_name == 'cognodb':
            config = DatabaseConfig.from_env("COGNODB")
            if not config.password:
                print(f"Missing credentials for {db_name}. Set COGNODB_* environment variables.")
                continue
            runner.add_database(db_name, CognoDBBenchmark(config, bench_config))
            print(f"Added {db_name} to benchmark suite")
        
        elif db_name == 'neo4j':
            config = DatabaseConfig.from_env("NEO4J")
            if not config.password:
                print(f"Missing credentials for {db_name}. Set NEO4J_* environment variables.")
                continue
            runner.add_database(db_name, Neo4jBenchmark(config, bench_config))
            print(f"Added {db_name} to benchmark suite")
        
        elif db_name == 'arangodb':
            config = DatabaseConfig.from_env("ARANGODB")
            if not config.password:
                print(f"Missing credentials for {db_name}. Set ARANGODB_* environment variables.")
                continue
            runner.add_database(db_name, ArangoDBBenchmark(config, bench_config))
            print(f"Added {db_name} to benchmark suite")
        
        elif db_name == 'cosmosdb':
            config = DatabaseConfig.from_env("COSMOSDB")
            if not config.password:
                print(f"Missing credentials for {db_name}. Set COSMOSDB_* environment variables.")
                continue
            runner.add_database(db_name, CosmosDBBenchmark(config, bench_config))
            print(f"Added {db_name} to benchmark suite")
        
        elif db_name == 'neptune':
            config = DatabaseConfig.from_env("NEPTUNE")
            if not config.password:
                print(f"Missing credentials for {db_name}. Set NEPTUNE_* environment variables.")
                continue
            runner.add_database(db_name, NeptuneBenchmark(config, bench_config))
            print(f"Added {db_name} to benchmark suite")
        
        else:
            print(f"WARNING {db_name} implementation not yet available")
    
    if not runner.databases:
        print("ERROR No databases configured. Exiting.")
        sys.exit(1)
    
    # Load dataset
    print(f"Loading dataset...")
    loader = DatasetLoader()
    if nodes:
        dataset_name = loader.create_synthetic_social_network(nodes)
        nodes_list, edges_list, dataset_info = loader.load_synthetic_dataset(dataset_name)
    else:
        nodes_list, edges_list, dataset_info = loader.prepare_benchmark_dataset(dataset_size)
    print(f"Dataset: {dataset_info.nodes:,} nodes, {dataset_info.edges:,} edges")
    
    # Run benchmarks
    asyncio.run(_run_benchmarks_async(runner, nodes_list, edges_list, output, dataset_info))


async def _run_benchmarks_async(runner, nodes, edges, output, dataset_info):
    """Run benchmarks asynchronously."""
    print("\nStarting benchmark execution...")
    
    results = await runner.run_all_benchmarks(nodes, edges)
    
    # Add metadata
    results["_metadata"] = {
        "dataset": dataset_info.__dict__,
        "timestamp": __import__("datetime").datetime.now().isoformat(),
        "benchmark_config": runner.bench_config.__dict__
    }
    
    # Ensure output directory exists
    os.makedirs(os.path.dirname(output), exist_ok=True)
    
    # Save results
    with open(output, 'w') as f:
        json.dump(results, f, indent=2)
    
    print(f"\nBenchmark completed! Results saved to: {output}")
    
    # Print summary
    print("\nBenchmark Summary:")
    for db_name, db_results in results.items():
        if db_name.startswith('_'):
            continue
        
        print(f"\n{db_name.upper()}:")
        if "error" in db_results:
            print(f"  Failed: {db_results['error']}")
        else:
            loading = db_results.get('data_loading', {})
            print(f"  Data Loading: {loading.get('nodes_per_sec', 0):.1f} nodes/sec, {loading.get('edges_per_sec', 0):.1f} edges/sec")
            
            traversals = db_results.get('traversals', {})
            if '1_hop_traversal' in traversals:
                p95 = traversals['1_hop_traversal']['p95_ms']
                print(f"  1-hop queries: {p95:.1f}ms (p95)")


@cli.command()
@click.argument('results_file')
def analyze_results(results_file):
    """Analyze benchmark results and generate report."""
    if not os.path.exists(results_file):
        print(f"Results file not found: {results_file}")
        sys.exit(1)
    
    with open(results_file, 'r') as f:
        results = json.load(f)
    
    print("Benchmark Analysis Report")
    print("=" * 40)
    
    # Dataset info
    if '_metadata' in results and 'dataset' in results['_metadata']:
        dataset = results['_metadata']['dataset']
        print(f"\nDataset: {dataset['name']}")
        print(f"Nodes: {dataset['nodes']:,}")
        print(f"Edges: {dataset['edges']:,}")
    
    # Performance comparison
    print(f"\n{'Database':<12} {'1-hop p95':<12} {'Load Time':<12} {'Status'}")
    print("-" * 50)
    
    for db_name, db_results in results.items():
        if db_name.startswith('_'):
            continue
        
        if "error" in db_results:
            print(f"{db_name:<12} {'ERROR':<12} {'ERROR':<12} FAIL")
        else:
            traversals = db_results.get('traversals', {})
            loading = db_results.get('data_loading', {})
            
            hop1_p95 = traversals.get('1_hop_traversal', {}).get('p95_ms', 0)
            total_load_time = loading.get('load_nodes', 0) + loading.get('load_edges', 0)
            
            print(f"{db_name:<12} {hop1_p95:<12.1f} {total_load_time:<12.1f} SUCCESS")


@cli.command()
@click.argument('results_file')
@click.option('--output-dir', '-o', default='results', help='Output directory for visualizations')
def visualize(results_file, output_dir):
    """Generate visualization charts from benchmark results."""
    if not os.path.exists(results_file):
        print(f"Results file not found: {results_file}")
        sys.exit(1)
    
    print(f"Generating visualizations from {results_file}...")
    generate_visualizations(results_file, output_dir)
    print(f"Visualizations saved to {output_dir}/")


@cli.command()
def setup_env():
    """Generate a template .env file for database credentials."""
    env_template = """# CognoDB Cloud Configuration
COGNODB_NAME=cognodb
COGNODB_HOST=your-instance-id.databases.cognodb.cloud
COGNODB_PORT=7687
COGNODB_USERNAME=cognodb
COGNODB_PASSWORD=your-generated-password
COGNODB_SSL=true
COGNODB_PROTOCOL=bolt+s

# Neo4j AuraDB Configuration (if using)
NEO4J_NAME=neo4j
NEO4J_HOST=your-instance-id.databases.neo4j.io
NEO4J_PORT=7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your-password
NEO4J_SSL=true
NEO4J_PROTOCOL=bolt+s

# ArangoDB Cloud Configuration (if using)
ARANGODB_NAME=arangodb
ARANGODB_HOST=your-instance-id.arangodb.cloud
ARANGODB_PORT=8529
ARANGODB_USERNAME=root
ARANGODB_PASSWORD=your-password
ARANGODB_SSL=true
ARANGODB_PROTOCOL=http

# Azure Cosmos DB Configuration (if using)
COSMOSDB_NAME=cosmosdb
COSMOSDB_HOST=your-account.gremlin.cosmos.azure.com
COSMOSDB_PORT=443
COSMOSDB_USERNAME=/dbs/your-database/colls/your-collection
COSMOSDB_PASSWORD=your-primary-key
COSMOSDB_SSL=true
COSMOSDB_PROTOCOL=wss

# Amazon Neptune Configuration (if using)
NEPTUNE_NAME=neptune
NEPTUNE_HOST=your-cluster.cluster-abc123.us-east-1.neptune.amazonaws.com
NEPTUNE_PORT=8182
NEPTUNE_USERNAME=neptune
NEPTUNE_PASSWORD=your-password
NEPTUNE_SSL=true
NEPTUNE_PROTOCOL=wss

# Benchmark Configuration
BENCH_ITERATIONS=100
BENCH_WARMUP=10
BENCH_CLIENTS=10
BENCH_MAX_CONN=50
BENCH_TIMEOUT=30
BENCH_SEED=42
"""
    
    with open('.env', 'w') as f:
        f.write(env_template)
    
    print("Created .env template file")
    print("Please edit .env with your actual database credentials")


if __name__ == '__main__':
    cli()