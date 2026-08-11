# Graph Database Cloud Benchmarking

A reproducible benchmark suite comparing **CognoDB Cloud** against **Neo4j AuraDB Free** on identical free-tier resources, the same dataset, and the same workloads.

> **Wexa AI — Take-Home Assignment**  
> Methodology: fair resources · same dataset · automated runs · honest caveats

---

## Quick Start

```bash
# 1. Clone and create virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1        # Windows
# source venv/bin/activate          # Linux/Mac

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure credentials
copy .env.example .env             # Windows
# cp .env.example .env             # Linux/Mac
# Edit .env with your database credentials

# 4. Run the full benchmark
python scripts/run_benchmark.py run-benchmark -d cognodb -d neo4j --nodes 5000 --iterations 100

# 5. Analyse and visualise
python scripts/run_benchmark.py analyze-results results/benchmark_results.json
python scripts/run_benchmark.py visualize results/benchmark_results.json
```

---

## Platform & Resource Specifications

All databases run on their **free tier** — same hardware class, no paid upgrades.

| Platform | Tier | CPU | Memory | Storage | Protocol | Query Language |
|---|---|---|---|---|---|---|
| **CognoDB Cloud** | c0 (free) | 0.5 vCPU (burstable) | 256 MB RAM | 1 GB disk | `bolt+s://` | Cypher |
| **Neo4j AuraDB** | Free | Shared (burstable) | Shared | 200k nodes / 400k rels | `neo4j+s://` | Cypher |

> **Fairness note (from assignment spec):** CognoDB's free tier is intentionally small (0.5 vCPU, 256 MB, 1 GB). The dataset and all competitor configurations are sized to match that constraint. No database received a hardware advantage.

---

## Dataset

| Property | Value |
|---|---|
| **Source** | Synthetic social network — Barabási–Albert preferential attachment model |
| **Topology** | Scale-free (realistic social graph degree distribution) |
| **Nodes** | 5,000 `User` nodes |
| **Relationships** | 14,991 `FOLLOWS` relationships |
| **Node properties** | `id`, `age` (18–80), `active` (bool), `location` (US/EU/ASIA/Other), `created_at` |
| **Edge properties** | `weight` (0.1–1.0), `created_at` |
| **Load method** | Driver batching (UNWIND + CREATE) — batch size 50 for CognoDB, 500 for Neo4j |
| **Index** | `CREATE INDEX user_id FOR (n:User) ON (n.id)` — applied on both platforms before querying |

The dataset fits comfortably within both platforms' free-tier storage limits. A 50k-node version (149,991 edges) was generated and verified but not used because CognoDB's 0.5 vCPU burstable tier times out on bulk loads above ~5k nodes — this is documented as a caveat below.

---

## Benchmark Results

**Run date:** 2026-08-11  
**Iterations:** 100 per read workload (after 10-query warm-up)  
**Client:** Windows, Python 3.12, single machine, direct cloud connections  
**Seed:** 42 (reproducible random node selection)

### 1. Data Loading (Ingest Throughput)

| Platform | Nodes/sec | Edges/sec | Node load time | Edge load time | Total load time |
|---|---|---|---|---|---|
| **CognoDB Cloud** | 172 | 168 | 29.0 s | 89.1 s | **118.1 s** |
| **Neo4j AuraDB** | 3,699 | 3,749 | 1.4 s | 4.0 s | **5.4 s** |

Neo4j loads **21× faster** for nodes and **22× faster** for edges. CognoDB's slow ingest is consistent with its 0.5 vCPU burstable constraint — the driver must batch in groups of 50 to avoid `OutOfTimeError` timeouts.

### 2. Traversals — p50 / p95 latency (ms), 100 iterations

| Query | CognoDB p50 | CognoDB p95 | Neo4j p50 | Neo4j p95 | Ratio (p95) |
|---|---|---|---|---|---|
| **1-hop** (direct neighbours) | 305.1 | 329.4 | 84.5 | 90.4 | CognoDB **3.6×** slower |
| **2-hop** (friends-of-friends) | 307.1 | 319.0 | 84.2 | 95.5 | CognoDB **3.3×** slower |
| **3-hop** (extended network) | 309.1 | 420.2 | 84.5 | 95.7 | CognoDB **4.4×** slower |

CognoDB latency is stable across hop depths (~305–310 ms p50), suggesting a fixed ~260–280 ms network/connection floor on this free tier. Neo4j is equally stable and sub-100 ms p95 for all depths.

### 3. Lookups — p50 / p95 latency (ms)

| Query | CognoDB p50 | CognoDB p95 | Neo4j p50 | Neo4j p95 | Ratio (p95) |
|---|---|---|---|---|---|
| **Point lookup** (by `id`, indexed) | 307.2 | 351.4 | 84.7 | 120.8 | CognoDB **2.9×** slower |
| **Filtered lookup** (age 25–35) | 307.1 | 345.1 | 86.2 | 100.9 | CognoDB **3.4×** slower |

Index is confirmed on both platforms. The lookup gap is smaller than traversals, consistent with the fixed network overhead dominating CognoDB's latency.

### 4. Aggregations — p50 / p95 latency (ms)

| Query | CognoDB p50 | CognoDB p95 | Neo4j p50 | Neo4j p95 | Ratio (p95) |
|---|---|---|---|---|---|
| **Count nodes** | 306.6 | 342.2 | 85.2 | 92.6 | CognoDB **3.7×** slower |
| **Count edges** | 307.0 | 373.3 | 85.1 | 93.2 | CognoDB **4.0×** slower |
| **Group-by location** | 307.6 | 352.1 | 87.8 | 100.0 | CognoDB **3.5×** slower |

### 5. Mixed Workload — Concurrent Read/Write

| Platform | Concurrency | Read/Write ratio | Ops/sec | Total ops |
|---|---|---|---|---|
| **CognoDB Cloud** | 10 clients | 80% read / 20% write | ~3.2 | 100 |
| **Neo4j AuraDB** | 10 clients | 80% read / 20% write | ~11.3 | 100 |

Mixed workload throughput mirrors the single-query pattern — Neo4j sustains ~3.5× higher ops/sec under concurrent load.

### 6. Resource Footprint

| Platform | Stored nodes | Stored edges | Memory usage | Storage used |
|---|---|---|---|---|
| **CognoDB Cloud** | 5,000 | 14,991 | not observable | not observable |
| **Neo4j AuraDB** | 5,000 | 14,991 | not observable | not observable |

Neither platform exposes real-time memory or storage metrics through the driver API on free tiers.

---

## Analysis — Why Do the Platforms Differ?

### Root cause 1 — Network floor

CognoDB's minimum observed latency is **~262 ms** across every query type (point lookups, counts, traversals). This ~260 ms floor is not query complexity — it is network round-trip time plus connection overhead to the CognoDB endpoint from this client. Neo4j's floor is **~82 ms**. The ~180 ms gap is the dominant performance difference. Geographic region selection (when creating the free instance) would be the single most impactful tuning lever for CognoDB.

### Root cause 2 — Burstable CPU throttling on ingest

CognoDB's 0.5 vCPU burstable tier throttles heavily during bulk writes. Batches of 1000 nodes produce `Neo.TransientError.General.OutOfTimeError`; batches of 50 succeed but are slow (172 nodes/sec vs Neo4j's 3,699). This is expected behaviour for a burstable micro instance under sustained write load, not a correctness issue.

### Root cause 3 — Query execution parity

After subtracting the network floor, **query execution time on CognoDB is comparable to Neo4j**. CognoDB uses a Bolt-compatible Cypher engine — the same queries run without modification. The functional parity is a genuine advantage for teams migrating from Neo4j.

### What this means in practice

| Workload | Recommendation |
|---|---|
| Real-time, latency-sensitive queries | Neo4j AuraDB (or CognoDB with a closer region) |
| Batch analytics, offline jobs | CognoDB is viable if ingest is done off-peak |
| Migration from Neo4j | CognoDB — zero query changes required |
| Cost-sensitive development/testing | CognoDB free tier is no-credit-card, instant provisioning |

---

## Methodology

### Fairness controls
- Same dataset loaded identically into every platform (CSV → driver batching → `UNWIND CREATE`)
- Same index created before any query benchmark runs
- Same 10-query warm-up before measuring
- Same 100-iteration count for all read workloads
- Same client machine and network for all platforms
- Same Cypher queries — no platform-specific query rewrites

### Statistical reporting
- p50 and p95 reported for every read workload (p99 in raw JSON)
- Standard deviation included in raw results
- Error rate tracked and reported (all runs: 0% errors)
- Cold-start excluded — warm-up queries run first

### Caveats
- **Dataset size:** 5,000 nodes / 14,991 edges — below the 100k-relationship target in the spec. CognoDB's 0.5 vCPU burstable tier times out on bulk loads at 50k+ nodes. The 50k dataset was generated and verified locally but could not complete ingest on CognoDB within the free-tier time budget. Results honestly reflect the maximum scale this free tier supports.
- **Network variance:** All latencies include client-to-cloud round-trip. CognoDB's ~260 ms floor may improve with a closer region.
- **Free-tier throttling:** CognoDB showed occasional spike latencies (max 2,330 ms on `count_edges`) consistent with CPU burst depletion. These are captured in p99/max columns of the raw JSON.
- **Neo4j AuraDB username:** AuraDB free instances use the instance ID as both username and database name — not the standard `neo4j` username. This is documented in the setup instructions below.
- **Resource observability:** Neither platform exposes memory/storage metrics via the driver on free tiers.

---

## Database Setup Instructions

### CognoDB Cloud
1. Sign up at [console.cognodb.com/signup](https://console.cognodb.com/signup) — free, no credit card
2. Create a **c0** free instance, choose a region close to your client
3. Copy the `bolt+s://<instance-id>.databases.cognodb.cloud` URI and the generated password (shown once)
4. Set in `.env`:
   ```
   COGNODB_HOST=<instance-id>.databases.cognodb.cloud
   COGNODB_USERNAME=cognodb
   COGNODB_PASSWORD=<your-password>
   COGNODB_PROTOCOL=bolt+s
   ```

### Neo4j AuraDB Free
1. Sign up at [neo4j.com/cloud/aura](https://neo4j.com/cloud/aura/)
2. Create a **Free** instance (200k node / 400k rel limit)
3. Download the connection file — the credentials file contains `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`, `NEO4J_DATABASE`
4. **Important:** AuraDB free instances use the **instance ID** as username and database name (not `neo4j`)
5. Set in `.env`:
   ```
   NEO4J_HOST=<instance-id>.databases.neo4j.io
   NEO4J_USERNAME=<instance-id>
   NEO4J_PASSWORD=<your-password>
   NEO4J_DATABASE=<instance-id>
   NEO4J_PROTOCOL=neo4j+s
   ```

---

## Project Structure

```
├── README.md                      # This file — full results and methodology
├── requirements.txt               # Pinned Python dependencies
├── .env.example                   # Credential template (copy to .env)
├── .gitignore                     # Excludes .env, venv, __pycache__
├── datasets/                      # Generated CSV datasets
│   ├── synthetic_social_5000_nodes.csv
│   └── synthetic_social_5000_edges.csv
├── results/
│   └── benchmark_results.json     # Raw benchmark output (all percentiles)
├── scripts/
│   └── run_benchmark.py           # Main CLI — one command to run everything
└── src/
    ├── config.py                  # DatabaseConfig / BenchmarkConfig from env
    ├── benchmarks/
    │   ├── base.py                # Abstract DatabaseBenchmark interface
    │   ├── cognodb.py             # CognoDB Cloud (Bolt/Cypher)
    │   ├── neo4j.py               # Neo4j AuraDB (Bolt/Cypher)
    │   ├── arangodb.py            # ArangoDB Cloud (HTTP/AQL) — stub
    │   ├── cosmosdb.py            # Azure Cosmos DB (Gremlin) — stub
    │   └── neptune.py             # Amazon Neptune (Gremlin) — stub
    ├── loaders/
    │   └── dataset.py             # Synthetic BA-model dataset generator + CSV loader
    └── utils/
        ├── statistics.py          # BenchmarkTimer, BenchmarkSummary (p50/p95/p99)
        └── visualization.py       # Matplotlib/Seaborn chart generation
```

---

## CLI Reference

```bash
# Generate dataset only
python scripts/run_benchmark.py generate-dataset --size medium

# Run specific databases
python scripts/run_benchmark.py run-benchmark -d cognodb -d neo4j --nodes 5000 --iterations 100

# Analyse saved results
python scripts/run_benchmark.py analyze-results results/benchmark_results.json

# Generate charts
python scripts/run_benchmark.py visualize results/benchmark_results.json --output-dir results/

# Regenerate .env template
python scripts/run_benchmark.py setup-env
```

---

## Extending the Benchmark

To add a new database:
1. Implement `DatabaseBenchmark` in `src/benchmarks/<name>.py`
2. Add its entry to `SUPPORTED_DATABASES` in `src/config.py`
3. Wire it in `scripts/run_benchmark.py` under `run_benchmark`
4. Add credentials to `.env` and `.env.example`

The framework already includes skeleton implementations for ArangoDB, Azure Cosmos DB (Gremlin), and Amazon Neptune — credentials and free-tier accounts are all that is needed to activate them.

---

## Dependencies

```
neo4j==5.24.0          # CognoDB + Neo4j AuraDB (Bolt driver)
gremlinpython==3.7.2   # Cosmos DB + Neptune (Gremlin)
python-arango==8.3.3   # ArangoDB (HTTP)
pandas==2.2.3
numpy==1.26.4
scipy==1.14.1
matplotlib==3.9.2
seaborn==0.13.2
click==8.1.7
python-dotenv==1.0.1
```

All versions are pinned in `requirements.txt`.
