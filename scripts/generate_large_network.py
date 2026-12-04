from __future__ import annotations

import csv
import random
from pathlib import Path


def main() -> None:
    rng = random.Random(2026)
    node_count = 100
    edges = {(node, (node + 1) % node_count) for node in range(node_count)}
    edges = {(min(u, v), max(u, v)) for u, v in edges}

    while len(edges) < 200:
        u, v = rng.sample(range(node_count), 2)
        edges.add((min(u, v), max(u, v)))

    demands = set()
    while len(demands) < 100:
        source, target = rng.sample(range(node_count), 2)
        demands.add((source, target))

    output = Path("data_assets/reseau_100_noeuds.csv")
    with output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(("type", "source", "target", "capacity", "weight", "demand"))
        for source, target in sorted(edges):
            writer.writerow(("link", source, target, rng.randint(50, 100),
                             rng.randint(1, 5), ""))
        for source, target in sorted(demands):
            writer.writerow(("demand", source, target, "", "",
                             round(rng.uniform(5, 25), 1)))

    print(f"Created {output}: {node_count} nodes, {len(edges)} links, "
          f"{len(demands)} traffic demands")


if __name__ == "__main__":
    main()
