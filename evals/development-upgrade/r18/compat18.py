"""Would the older syntax filter reject these exact final TypeScript files?"""
from pathlib import Path
import tempfile

from print_cases import TS, probes
from replay18 import Project, archive, write


def inspect(run):
    task = run["task"]
    result = {k: run[k] for k in ("job", "tier", "task", "arm")}
    with tempfile.TemporaryDirectory() as folder:
        project = Project(Path(folder))
        project.build_flags = ("--expanded",)
        original = project.files(task)
        blocked = []
        for owner, source in run["turns"][-1]["files"].items():
            if owner not in TS or owner == "Delay" or source == original[owner]:
                continue
            project.write({owner: source})
            try:
                project.check([row for row in probes(task) if row[0] == owner])
            except ValueError as exc:
                if str(exc) != "unsupported TypeScript ExpressionStatement":
                    raise
                blocked.append(owner)
            finally:
                project.write({owner: original[owner]})
    return dict(**result, blocked=" ".join(blocked))


if __name__ == "__main__":
    write([inspect(run) for run in archive() if run["task"] in ("A", "T")])
