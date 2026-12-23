"""Compare curriculum construction on two explicitly trusted engine files."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import statistics
import sys
import time


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module.Curriculum


def fixture(n, width):
    keys = [f"node{i}" for i in range(n)]
    items = [{"id": key, "title": key, "objective": "Apply " + key,
              "prerequisites": keys[max(0, i-width):i]}
             for i, key in enumerate(keys)]
    return {"domain": "synthetic", "concepts": items[::-1]}, tuple(keys)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    paths = {"baseline": args.baseline, "candidate": args.candidate}
    engines = {k: load(k, p) for k, p in paths.items()}
    rows = []
    for width in (1, 4):
        for n in (200, 400, 800):
            data, expected = fixture(n, width)
            for engine in engines.values():
                assert engine(data).order == expected
            samples = {name: [] for name in engines}
            for i in range(5):
                names = list(engines)
                if i % 2:
                    names.reverse()
                for name in names:
                    begin = time.perf_counter_ns()
                    order = engines[name](data).order
                    samples[name].append(time.perf_counter_ns() - begin)
                    assert order == expected
            rows.append({"nodes": n, "max_prerequisites": width,
                         "samples_ns": samples,
                         "median_ns": {k: statistics.median(v) for k, v in samples.items()}})
    print(json.dumps({"python": platform.python_version(), "os": platform.system(),
                      "machine": platform.machine(),
                      "engine_sha256": {k: hashlib.sha256(p.read_bytes()).hexdigest()
                                        for k, p in paths.items()},
                      "rows": rows}, indent=2))


if __name__ == "__main__":
    main()
