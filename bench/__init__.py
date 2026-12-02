"""Benchmark harness for the indexing and query-optimization experiments (X1–X5).

Modules
  model         dataclasses describing an experiment (Experiment, Config, Query)
  experiments   the five experiment definitions
  db            connection and index management
  measure       timing runs and reading EXPLAIN plans
  environment   hardware and PostgreSQL settings, recorded with the results
  results       output paths and CSV/plan writers
  run           command-line entry point (python -m bench.run)
  charts        figures and tables from the CSVs (python -m bench.charts)
"""
