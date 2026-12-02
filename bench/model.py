"""What an experiment is: index configurations crossed with queries on one table."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Config:
    """One index configuration. A name containing "forced" marks a plan forced via settings."""
    name: str
    indexes: list[str] = field(default_factory=list)   # CREATE INDEX statements (bx_* names)
    settings: list[str] = field(default_factory=list)  # SET statements, reset after the config


@dataclass
class Query:
    name: str
    sql: str


@dataclass
class Experiment:
    id: str
    title: str
    table: str
    configs: list[Config]
    queries: list[Query]
    setup: list[str] = field(default_factory=list)       # run once, before the first config
    teardown: list[str] = field(default_factory=list)    # run once, after the last config
    facts: dict[str, str] = field(default_factory=dict)  # name -> single-value SQL, recorded
