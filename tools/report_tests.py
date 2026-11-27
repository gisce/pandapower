"""Summarize one CI matrix job using its JUnit and Cobertura reports."""
from collections import Counter
from pathlib import Path
import sys
from xml.etree import ElementTree as ET


def summary(directory):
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
    return "\n".join(lines)


if __name__ == "__main__":
    print(summary(Path(sys.argv[1])))
