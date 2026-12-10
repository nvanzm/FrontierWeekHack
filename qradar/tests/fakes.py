"""Fake runners for the tests: real offline agents, observed, deliberately malformed, or standing in for Foundry."""

import copy
import json
from collections import Counter
from types import SimpleNamespace

from qradar_core import agents as A


class RecordingRunner(A.AgentRunner):
    """Offline runner that records every payload per agent."""

    def __init__(self):
        super().__init__("offline")
        self.payloads = {}

    def run(self, spec, payload, ctx, *args, **kwargs):
        self.payloads.setdefault(spec.key, []).append(copy.deepcopy(payload))
        return super().run(spec, payload, ctx, *args, **kwargs)


class MalformedRunner(A.AgentRunner):
    """
    Runs the real offline agent (so tools and run state stay realistic), then returns crafted data with the
    wrong shape for the agents in `overrides`, as a model could (valid JSON, wrong shape).
    """

    def __init__(self, overrides):
        super().__init__("offline")
        self.overrides = overrides
        self.calls = Counter()

    def run(self, spec, payload, ctx, *args, **kwargs):
        self.calls[spec.key] += 1
        real = super().run(spec, payload, ctx, *args, **kwargs)
        if spec.key not in self.overrides:
            return real
        data = self.overrides[spec.key](ctx, real.data)
        return A.AgentResult(key=spec.key, data=data, text=json.dumps(data, default=str), backend="fake")


class FakeRunner:
    """Stands in for AgentRunner on the Foundry backend. `answer(spec, payload, intro)` returns the parsed JSON (as
    AgentRunner.run would) or raises, like an HTTP 429 or invalid JSON with allow_fallback=False."""
    backend = "foundry"

    def __init__(self, answer):
        self.answer = answer
        self.calls = []

    def run(self, spec, payload, ctx, intro="", allow_fallback=None):
        self.calls.append({"agent": spec.key, "intro": intro, "allow_fallback": allow_fallback})
        return SimpleNamespace(data=self.answer(spec, payload, intro), input_tokens=10, output_tokens=5)


class FakeFoundryRunner(FakeRunner):
    """For main(): the Q-Radar pipeline agents answer with their deterministic offline behaviour; MODE B
    classification, the baseline and the judge answer through `answer` (which may raise)."""
    openai = None

    def ensure_agents(self, specs, redeploy=False):
        return []

    def close(self):
        pass

    def run(self, spec, payload, ctx, intro="", allow_fallback=None):
        if spec.key in A.AGENTS and not intro.startswith("MODE B"):
            return A.AgentResult(key=spec.key, data=spec.offline(ctx, payload), text="", backend="foundry")
        return super().run(spec, payload, ctx, intro, allow_fallback)
