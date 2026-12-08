"""Fake runners for pipeline tests: real offline agents, observed or deliberately malformed."""

import copy
import json
from collections import Counter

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
