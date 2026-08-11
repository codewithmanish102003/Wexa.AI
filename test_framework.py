#!/usr/bin/env python3
"""
Test the benchmark framework without requiring database connections.
"""
import asyncio
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.loaders.dataset import DatasetLoader
from src.utils.statistics import BenchmarkTimer, BenchmarkSummary


async def test_dataset_loading():
    """Test dataset loading functionality."""
    print(">>> Testing dataset loading...")
    
    loader = DatasetLoader()
    nodes, edges, dataset_info = loader.create_small_test_dataset()
    
    print(f"OK Loaded test dataset:")
    print(f"   - {len(nodes)} nodes: {[n.id for n in nodes]}")
    print(f"   - {len(edges)} edges: {[f'{e.source_id}->{e.target_id}' for e in edges]}")
    print(f"   - Properties: {dataset_info.properties}")
    
    return nodes, edges, dataset_info


async def test_statistics():
    """Test benchmark timing and statistics."""
    print("\n>>> Testing benchmark statistics...")
    
    # Simulate some benchmark results
    from src.utils.statistics import BenchmarkResult
    
    results = []
    
    # Simulate timing different operations
    for i in range(10):
        # Simulate successful operations with varying times
        import time
        import random
        
        with BenchmarkTimer(f"test_operation_{i}") as timer:
            # Simulate work
            await asyncio.sleep(random.uniform(0.001, 0.01))
        
        results.append(timer.to_result({"iteration": i}))
    
    # Generate summary statistics
    summary = BenchmarkSummary.from_results("test_operation", results)
    
    print(f"OK Statistics test completed:")
    print(f"   - Total runs: {summary.total_runs}")
    print(f"   - Mean latency: {summary.mean_ms:.2f}ms")
    print(f"   - P95 latency: {summary.p95_ms:.2f}ms")
    print(f"   - Throughput: {summary.throughput_ops_sec:.1f} ops/sec")
    
    return summary


async def test_medium_dataset_generation():
    """Test generating a medium-sized dataset."""
    print("\n>>> Testing medium dataset generation...")
    
    loader = DatasetLoader()
    dataset_name = loader.create_synthetic_social_network(1000)  # Small version of medium
    
    nodes, edges, dataset_info = loader.load_synthetic_dataset(dataset_name)
    
    print(f"OK Generated and loaded medium dataset:")
    print(f"   - Dataset: {dataset_info.name}")
    print(f"   - Nodes: {dataset_info.nodes:,}")
    print(f"   - Edges: {dataset_info.edges:,}")
    print(f"   - Node labels: {dataset_info.node_labels}")
    print(f"   - Edge labels: {dataset_info.edge_labels}")
    
    return dataset_info


async def main():
    """Run all framework tests."""
    print(">>> Testing Graph Database Benchmark Framework")
    print("=" * 50)
    
    try:
        # Test dataset loading
        await test_dataset_loading()
        
        # Test statistics
        await test_statistics()
        
        # Test medium dataset generation
        await test_medium_dataset_generation()
        
        print("\nOK All framework tests passed!")
        print("\nNext steps:")
        print("   1. Set up CognoDB Cloud account and credentials")
        print("   2. Update .env file with connection details")
        print("   3. Run: python scripts/run_benchmark.py run-benchmark")
        
    except Exception as e:
        print(f"\nERROR Test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())