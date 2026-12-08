#!/usr/bin/env python3
"""Run a MemoryMesh scenario from a JSON file and print results."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from memorymesh import MemoryMesh
from memorymesh.scenarios import load_scenario_data, run_scenario, print_scenario_result


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python examples/run_scenario.py <scenario.json>")
        print("\nAvailable scenarios:")
        scenarios_dir = Path(__file__).parent.parent / "scenarios"
        for f in sorted(scenarios_dir.glob("*.json")):
            print(f"  {f}")
        return

    mesh = MemoryMesh()
    data = load_scenario_data(sys.argv[1])
    result = run_scenario(mesh, data)
    print_scenario_result(result)

    print(f"\n  Exporting graph to /tmp/scenario_export.json")
    mesh.save("/tmp/scenario_export.json")


if __name__ == "__main__":
    main()
