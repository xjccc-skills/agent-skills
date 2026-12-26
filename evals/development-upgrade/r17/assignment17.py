"""Post-trial local parameter assignment diagnostic. Never issue new inference requests."""
from pathlib import Path
import tempfile
from unittest.mock import patch

import trial17
from replay17 import Project, archive, score, write
from sweep17 import inspect


class ParameterProject(Project):
    def __init__(self, folder):
        super().__init__(folder)
        self.build_flags += ("--scalar-parameter-assignment",)


def flagged(run):
    return any(a.get("error") == "unsupported TypeScript ExpressionStatement"
               for t in run["turns"] for s in t["stages"] for a in s["attempts"])


def review(run):
    info = {k: run[k] for k in ("tier", "task", "arm", "order", "job")}
    try:
        with patch.object(trial17, "Project", ParameterProject):
            altered = trial17.trial(run["task"], run["arm"], run["tier"], run["digest"], iter(run["calls"]))
    except (StopIteration, RuntimeError) as exc:
        if isinstance(exc, RuntimeError) and str(exc) != "request differs":
            raise
        return dict(**info, same_calls=False, status="needs new inference", score="", failures="")
    if altered["calls"] != run["calls"]:
        return dict(**info, same_calls=False, status="different call count", score="", failures="")
    with tempfile.TemporaryDirectory() as tmp:
        project = ParameterProject(Path(tmp))
        project.write(altered["turns"][-1]["files"])
        result = score(project, run["task"])
        failures = inspect(project, run["task"])["failed"]
    return dict(**info, same_calls=True, status=altered["stop"], score=result, failures=failures)


if __name__ == "__main__":
    write([review(r) for r in archive() if flagged(r)])
