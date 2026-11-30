"""Summarize one CI matrix job using its JUnit and Cobertura reports."""
import argparse
import ast
from collections import Counter
from pathlib import Path
import re
from xml.etree import ElementTree as ET


def migration_coverage(cobertura, package):
    """Use the measured source revision to attribute XML line and branch counts."""
    targets = {"convert_format.py": ("convert_format", "_legacy_costs", "_add_nominal_power"),
               "file_io.py": ("from_json_dict",)}
    rows = ["", "| GISCE compatibility path | Statements | Branches |",
            "|---|---:|---:|"]
    for filename, names in targets.items():
        measured = next(cls for cls in cobertura.iter("class")
                        if cls.get("filename") in (filename, "pandapower/" + filename))
        functions = {node.name: node for node in ast.parse((package / filename).read_bytes()).body
                     if isinstance(node, ast.FunctionDef)}
        for name in names:
            function = functions[name]
            statements = hits = covered = branches = 0
            for line in measured.iter("line"):
                if not function.lineno <= int(line.get("number")) <= function.end_lineno:
                    continue
                statements += 1
                hits += int(line.get("hits")) > 0
                if "condition-coverage" in line.attrib:
                    reached, total = re.search(r"\((\d+)/(\d+)\)", line.get("condition-coverage")).groups()
                    covered += int(reached)
                    branches += int(total)
            rows.append("| `%s` | %d/%d | %d/%d |" % (name, hits, statements, covered, branches))
    return rows


def summary(directory, package=None):
    if package is None:
        package = Path(__file__).resolve().parents[1] / "pandapower"
    lines = ["| Backend | Collected | Passed | Failed | Errors | Skipped | Expected failures |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for name, filename in (("Without Numba", "tests.xml"), ("With Numba", "accelerated.xml")):
        path = directory / filename
        if not path.exists():
            lines.append("| %s | Report unavailable | | | | | |" % name)
            continue
        counts = Counter()
        for case in ET.parse(path).iter("testcase"):
            counts["collected"] += 1
            if case.find("error") is not None:
                counts["error"] += 1
            elif case.find("failure") is not None:
                counts["failure"] += 1
            elif case.find("skipped") is not None:
                counts["xfail" if case.find("skipped").get("type") == "pytest.xfail" else "skip"] += 1
            else:
                counts["passed"] += 1
        lines.append("| %s | %d | %d | %d | %d | %d | %d |" %
                     ((name,) + tuple(counts[k] for k in ("collected", "passed", "failure", "error", "skip", "xfail"))))
    for name, filename in (("Without Numba", "core.xml"), ("Both backends", "coverage.xml")):
        path = directory / filename
        if path.exists():
            cov = ET.parse(path).getroot()
            lc, lv, bc, bv = [int(cov.get(k)) for k in
                              ("lines-covered", "lines-valid", "branches-covered", "branches-valid")]
            lines.extend(["", "%s covered %d/%d statements and %d/%d branches (%.2f%% combined)." %
                          (name, lc, lv, bc, bv, 100. * (lc + bc) / (lv + bv))])
            if filename == "coverage.xml":
                lines.extend(migration_coverage(cov, package))
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path)
    parser.add_argument("--package", type=Path, help="pandapower directory from the measured revision")
    args = parser.parse_args()
    print(summary(args.reports, args.package))
