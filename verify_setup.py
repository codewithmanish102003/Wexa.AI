#!/usr/bin/env python3
"""
Comprehensive setup verification for the graph database benchmark suite.
"""
import sys
import os
import subprocess
from pathlib import Path


def check_python_version():
    """Verify Python version compatibility."""
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 9):
        print(f"ERROR Python {version.major}.{version.minor} detected. Python 3.9+ required.")
        return False
    print(f"OK Python {version.major}.{version.minor} - Compatible")
    return True


def check_virtual_environment():
    """Check if running in a virtual environment."""
    in_venv = hasattr(sys, 'real_prefix') or (hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix)
    if in_venv:
        print("OK Virtual environment detected")
        return True
    else:
        print("WARNING Not in virtual environment. Consider creating one:")
        print("   python -m venv venv")
        print("   .\\venv\\Scripts\\Activate.ps1  # Windows")
        print("   source venv/bin/activate      # Linux/Mac")
        return False


def check_dependencies():
    """Verify all required packages are installed."""
    try:
        import neo4j
        print("  - neo4j: OK")
        
        from gremlin_python.driver import client
        print("  - gremlinpython: OK")
        
        import pandas
        print("  - pandas: OK")
        
        import numpy
        print("  - numpy: OK")
        
        import click
        print("  - click: OK")
        
        import yaml
        print("  - yaml: OK")
        
        print("OK All core dependencies installed")
        return True
    except ImportError as e:
        print(f"ERROR Missing dependency: {e}")
        print("   Run: pip install -r requirements.txt")
        return False


def check_project_structure():
    """Verify project directory structure."""
    required_paths = [
        "src/",
        "src/benchmarks/",
        "src/loaders/",
        "src/utils/",
        "scripts/",
        "datasets/",
        "results/",
        "docs/",
        "requirements.txt",
        "README.md"
    ]
    
    missing = []
    for path in required_paths:
        if not Path(path).exists():
            missing.append(path)
    
    if missing:
        print(f"ERROR Missing project files: {missing}")
        return False
    
    print("OK Project structure complete")
    return True


def check_framework_imports():
    """Test if the benchmark framework can be imported."""
    try:
        sys.path.insert(0, str(Path(__file__).parent))
        
        from src.config import DatabaseConfig, BenchmarkConfig
        from src.loaders.dataset import DatasetLoader
        from src.benchmarks.base import BenchmarkRunner
        from src.benchmarks.cognodb import CognoDBBenchmark
        from src.utils.statistics import BenchmarkTimer, BenchmarkSummary
        
        print("OK Benchmark framework imports successful")
        return True
    except ImportError as e:
        print(f"ERROR Framework import failed: {e}")
        return False


def check_environment_file():
    """Check for environment configuration."""
    env_file = Path(".env")
    if env_file.exists():
        print("OK Environment file (.env) exists")
        
        # Check for CognoDB config
        content = env_file.read_text()
        if "COGNODB_HOST" in content and "COGNODB_PASSWORD" in content:
            if "your-instance-id" not in content and "your-generated-password" not in content:
                print("OK CognoDB credentials appear configured")
                return True
            else:
                print("WARNING CognoDB credentials need to be updated in .env file")
                return False
        else:
            print("WARNING CognoDB credentials missing from .env file")
            return False
    else:
        print("WARNING Environment file not found. Run: python scripts/run_benchmark.py setup-env")
        return False


def check_cli_functionality():
    """Test CLI commands."""
    try:
        # Test CLI help
        result = subprocess.run([sys.executable, "scripts/run_benchmark.py", "--help"], 
                              capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            print("OK CLI functionality working")
            return True
        else:
            print(f"ERROR CLI test failed: {result.stderr}")
            return False
    except Exception as e:
        print(f"ERROR CLI test error: {e}")
        return False


def run_quick_test():
    """Run a quick framework test."""
    try:
        # Test dataset generation
        result = subprocess.run([sys.executable, "test_framework.py"], 
                              capture_output=True, text=True, timeout=30)
        if result.returncode == 0:
            print("OK Framework test passed")
            return True
        else:
            print(f"ERROR Framework test failed: {result.stderr}")
            return False
    except Exception as e:
        print(f"ERROR Framework test error: {e}")
        return False


def main():
    """Run all verification checks."""
    print(">>> Graph Database Benchmark Setup Verification")
    print("=" * 50)
    
    checks = [
        ("Python Version", check_python_version),
        ("Virtual Environment", check_virtual_environment),
        ("Dependencies", check_dependencies),
        ("Project Structure", check_project_structure),
        ("Framework Imports", check_framework_imports),
        ("Environment Configuration", check_environment_file),
        ("CLI Functionality", check_cli_functionality),
        ("Framework Test", run_quick_test),
    ]
    
    passed = 0
    total = len(checks)
    
    for name, check_func in checks:
        print(f"\n>>> Checking {name}...")
        try:
            if check_func():
                passed += 1
            else:
                pass  # Error already printed
        except Exception as e:
            print(f"ERROR {name} check failed with exception: {e}")
    
    print(f"\nResults: {passed}/{total} checks passed")
    
    if passed == total:
        print("\nSETUP VERIFICATION PASSED!")
        print("\nReady for benchmarking:")
        print("   1. Set up CognoDB Cloud account")
        print("   2. Update .env with your credentials") 
        print("   3. Run: python scripts/run_benchmark.py run-benchmark")
        return True
    else:
        print(f"\nSETUP VERIFICATION FAILED ({total - passed} issues)")
        print("   Please fix the issues above before proceeding.")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)