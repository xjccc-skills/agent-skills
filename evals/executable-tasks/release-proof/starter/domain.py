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
    states = {
        observation.stage: observation.state
        for observation in evidence
        if observation.candidate.version == candidate.version
    }
    for stage in STAGES:
        state = states.get(stage)
        if state == "fail":
            return f"{stage}_failed"
        if state != "pass":
            return f"waiting_{stage}"
    return "available"
