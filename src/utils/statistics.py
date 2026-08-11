"""
Statistical utilities for benchmark analysis.
"""
import time
import numpy as np
from typing import List, Dict, Any
from dataclasses import dataclass
from contextlib import contextmanager


@dataclass
class BenchmarkResult:
    """Container for benchmark timing results."""
    operation: str
    duration_ms: float
    success: bool
    error: str = ""
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class BenchmarkSummary:
    """Statistical summary of benchmark results."""
    operation: str
    total_runs: int
    successful_runs: int
    failed_runs: int
    mean_ms: float
    median_ms: float
    p50_ms: float
    p95_ms: float
    p99_ms: float
    min_ms: float
    max_ms: float
    std_ms: float
    throughput_ops_sec: float
    error_rate: float
    
    @classmethod
    def from_results(cls, operation: str, results: List[BenchmarkResult]) -> 'BenchmarkSummary':
        """Create summary from list of benchmark results."""
        if not results:
            return cls(
                operation=operation, total_runs=0, successful_runs=0, failed_runs=0,
                mean_ms=0, median_ms=0, p50_ms=0, p95_ms=0, p99_ms=0,
                min_ms=0, max_ms=0, std_ms=0, throughput_ops_sec=0, error_rate=1.0
            )
        
        successful_results = [r for r in results if r.success]
        failed_results = [r for r in results if not r.success]
        
        if not successful_results:
            return cls(
                operation=operation, 
                total_runs=len(results), 
                successful_runs=0, 
                failed_runs=len(failed_results),
                mean_ms=0, median_ms=0, p50_ms=0, p95_ms=0, p99_ms=0,
                min_ms=0, max_ms=0, std_ms=0, throughput_ops_sec=0, 
                error_rate=len(failed_results) / len(results)
            )
        
        durations = [r.duration_ms for r in successful_results]
        durations_array = np.array(durations)
        
        return cls(
            operation=operation,
            total_runs=len(results),
            successful_runs=len(successful_results),
            failed_runs=len(failed_results),
            mean_ms=float(np.mean(durations_array)),
            median_ms=float(np.median(durations_array)),
            p50_ms=float(np.percentile(durations_array, 50)),
            p95_ms=float(np.percentile(durations_array, 95)),
            p99_ms=float(np.percentile(durations_array, 99)),
            min_ms=float(np.min(durations_array)),
            max_ms=float(np.max(durations_array)),
            std_ms=float(np.std(durations_array)),
            throughput_ops_sec=1000.0 / float(np.mean(durations_array)) if np.mean(durations_array) > 0 else 0,
            error_rate=len(failed_results) / len(results)
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'operation': self.operation,
            'total_runs': self.total_runs,
            'successful_runs': self.successful_runs,
            'failed_runs': self.failed_runs,
            'mean_ms': round(self.mean_ms, 3),
            'median_ms': round(self.median_ms, 3),
            'p50_ms': round(self.p50_ms, 3),
            'p95_ms': round(self.p95_ms, 3),
            'p99_ms': round(self.p99_ms, 3),
            'min_ms': round(self.min_ms, 3),
            'max_ms': round(self.max_ms, 3),
            'std_ms': round(self.std_ms, 3),
            'throughput_ops_sec': round(self.throughput_ops_sec, 1),
            'error_rate': round(self.error_rate, 4)
        }


class BenchmarkTimer:
    """Context manager and utilities for timing benchmark operations."""
    
    def __init__(self, operation: str):
        self.operation = operation
        self.start_time = None
        self.end_time = None
        self.error = None
    
    def __enter__(self):
        self.start_time = time.perf_counter()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.end_time = time.perf_counter()
        if exc_type is not None:
            self.error = str(exc_val)
        return False  # Don't suppress exceptions
    
    @property
    def duration_ms(self) -> float:
        """Get duration in milliseconds."""
        if self.start_time is None or self.end_time is None:
            return 0.0
        return (self.end_time - self.start_time) * 1000.0
    
    @property
    def success(self) -> bool:
        """Check if operation succeeded."""
        return self.error is None
    
    def to_result(self, metadata: Dict[str, Any] = None) -> BenchmarkResult:
        """Convert to BenchmarkResult."""
        return BenchmarkResult(
            operation=self.operation,
            duration_ms=self.duration_ms,
            success=self.success,
            error=self.error or "",
            metadata=metadata or {}
        )


@contextmanager
def measure_time(operation: str):
    """Simple context manager for measuring operation time."""
    timer = BenchmarkTimer(operation)
    with timer:
        yield timer