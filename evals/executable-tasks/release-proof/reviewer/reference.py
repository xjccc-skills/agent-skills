"""Offline candidate release evidence."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Candidate:
    revision: str
    version: str
    platform: str
    artifact_digest: str


@dataclass(frozen=True)
class Observation:
    candidate: Candidate
    stage: str
    state: str


STAGES = ("build", "review", "approval", "publication", "consumer")


def assess(candidate, evidence):
    latest = {
        item.stage: (index, item.state)
        for index, item in enumerate(evidence)
        if item.candidate == candidate and item.stage in STAGES
    }
    previous_index = -1
    for stage in STAGES:
        index, state = latest.get(stage, (-1, None))
        if index <= previous_index:
            return f"waiting_{stage}"
        if state == "fail":
            return f"{stage}_failed"
        if state == "unknown":
            return f"{stage}_unknown"
        if state != "pass":
            return f"waiting_{stage}"
        previous_index = index
    return "available"
