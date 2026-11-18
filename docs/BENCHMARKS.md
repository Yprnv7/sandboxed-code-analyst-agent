# Sandboxed Code Analyst Agent Benchmark Results

- **Evaluation Date:** 2026-11-18
- **Hardware Platform:** Apple A18 Pro (8.0 GB RAM)
- **Operating System:** Darwin 25.4.0
- **Python Version:** 3.14.6

---

## 1. Deterministic AST Security Screening

| Metric | Result | Notes |
| :--- | :--- | :--- |
| **Exploits Tested** | `100` malicious vectors | Sockets, subprocesses, os, dunder traversal, eval |
| **Interception Rate** | **`100.0%`** | 100% of malicious calls blocked before execution |
| **Median Screening Latency (p50)** | **`13.21 µs`** | Static AST node traversal |
| **95th Percentile Latency (p95)** | **`20.12 µs`** | Deep AST attribute inspection |

---

## 2. Micro-Sandbox Execution Latency & Overhead

| Percentile | Latency (ms) | Notes |
| :--- | :--- | :--- |
| **p50 (Median)** | **`0.057 ms`** | ThreadPool execution + stdout/stderr capture |
| **p95** | **`0.112 ms`** | In-process restricted namespace overhead |
| **p99** | **`0.183 ms`** | Tail latency across `100` runs |
| **Mean** | **`0.097 ms`** | Average end-to-end sandbox execution |

---

## 3. Automated Self-Healing Error Recovery

| Metric | Result | Notes |
| :--- | :--- | :--- |
| **Error Scenarios Tested** | `50` trials | Missing imports, ZeroDivisionError, syntax defects |
| **Successful Auto-Recovery Rate** | **`100.0%`** | Repaired via diagnostics feedback loop |
| **Median Repair Latency (p50)** | **`0.162 ms`** | Error diagnosis + re-execution cycle |

---

## Reproduce Benchmarks

```bash
python scripts/run_sandbox_benchmarks.py
```
