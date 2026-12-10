"""
The challenge 1 program (agents.py): a Trend Analysis Agent that answers with malformed interpretation items must
not take the demo down, and what it did say stays visible. Offline only: no Azure, no network.
"""

import dataclasses
import sys

from qradar_core import agents as A

import agents as CLI


def test_challenge1_main_skips_malformed_interpretation_items(monkeypatch, capsys):
    def malformed_trend(ctx, payload):
        return {"interpretation": ["loose", 5, None, {"text": None, "claim_refs": "C-VAC-x"},
                                   {"text": "Real statement.", "claim_refs": ["C-1", 2, {"id": "C-3"}]}]}

    monkeypatch.setenv("QRADAR_DATA_MODE", "mock")
    monkeypatch.setitem(A.AGENTS, "trend", dataclasses.replace(A.AGENTS["trend"], offline=malformed_trend))
    monkeypatch.setattr(sys, "argv", ["agents.py", "--offline"])
    CLI.main()
    out = capsys.readouterr().out
    # references stay visible (as text) instead of being dropped silently
    assert '   - Real statement.  [C-1, 2, {"id": "C-3"}]' in out
    assert "   -   [C-VAC-x]" in out
    assert "Done:" in out
