"""
The output contract of every agent (agent_output.py): valid JSON with the WRONG SHAPE is coerced per agent, and
unusable output raises ValueError so AgentRunner.run falls back to the deterministic agent.
"""

import copy

import pytest

from qradar_core.agent_output import NO_ADVICE_TEXT, normalize_output, normalize_statements

from samples import WELL_FORMED


@pytest.mark.parametrize("key", sorted(WELL_FORMED))
def test_well_formed_output_is_unchanged(key):
    data = copy.deepcopy(WELL_FORMED[key])
    assert normalize_output(key, data) == WELL_FORMED[key]
    assert data == WELL_FORMED[key]  # the input is not mutated


@pytest.mark.parametrize("key", sorted(WELL_FORMED))
def test_normalizing_twice_changes_nothing(key):
    """The pipeline normalises again after AgentRunner.run: that must be harmless."""
    once = normalize_output(key, {"junk": 1, **copy.deepcopy(WELL_FORMED[key])})
    assert normalize_output(key, copy.deepcopy(once)) == once


@pytest.mark.parametrize("data", [None, [], ["a"], "text", 5])
def test_unusable_output_raises_value_error(data):
    with pytest.raises(ValueError):
        normalize_output("strategy", data)


@pytest.mark.parametrize("key", ["baseline", "judge"])
def test_agents_without_a_known_shape_pass_through(key):
    data = {"groundedness": {"score": "5"}, "roles": "none", "recommendations": {"x": 1}}
    assert normalize_output(key, data) is data


# --- per agent ---------------------------------------------------------------------------------------------


def test_research_shape():
    out = normalize_output(
        "research", {"queries_used": "AI Engineer", "sources": "mock", "coverage_notes": None, "extra": 1}
    )
    assert out == {"queries_used": [], "sources": ["mock"], "coverage_notes": "", "extra": 1}
    out = normalize_output(
        "research",
        {"queries_used": {"dataset": "vacancies", "query": "x"}, "sources": [{"id": "mock"}, 3, "", "cache"]},
    )
    assert out["queries_used"] == [{"dataset": "vacancies", "query": "x"}]
    assert out["sources"] == ["cache"] and out["coverage_notes"] == ""


def test_trend_interpretation_shape():
    # a list of strings: dropped; a single object: wrapped
    assert normalize_output("trend", {"interpretation": ["Strong growth for AI Engineer."]})["interpretation"] == []
    single = normalize_output("trend", {"interpretation": {"text": "x", "claim_refs": []}})
    assert single["interpretation"] == [{"text": "x", "claim_refs": []}]
    out = normalize_output(
        "trend",
        {
            "interpretation": [
                {"text": None, "claim_refs": "C-VAC-ai_engineer-growth"},
                "loose",
                7,
                None,
                {"text": ["Part 1.", "Part 2."], "claim_refs": [{"id": "C-1"}, 5, "C-2"]},
            ],
            "uncertainty_notes": "one note",
            "classified": "12",
        },
    )
    # references stay visible as strings: validation rejects an unknown claim instead of silently dropping it
    assert out["interpretation"] == [
        {"text": "", "claim_refs": ["C-VAC-ai_engineer-growth"]},
        {"text": "Part 1. Part 2.", "claim_refs": ['{"id": "C-1"}', "5", "C-2"]},
    ]
    assert out["uncertainty_notes"] == ["one note"] and out["classified"] == 12
    assert normalize_output("trend", {"uncertainty_notes": [None, "a", {"b": 1}]})["uncertainty_notes"] == [
        "a",
        '{"b": 1}',
    ]


@pytest.mark.parametrize(
    "value,expected",
    [
        (None, 0),
        ("many", 0),
        (True, 0),
        (3.9, 3),
        (" 4 ", 4),
        ([1], 0),
        (float("nan"), 0),
        (float("inf"), 0),
        ("Infinity", 0),
    ],
)
def test_trend_classified_is_an_int(value, expected):
    assert normalize_output("trend", {"classified": value})["classified"] == expected


def test_trend_mode_b_classification_is_kept():
    """challenge 3 (qradar_classify) runs the Trend Agent in MODE B and reads role/skills/seniority."""
    out = normalize_output("trend", {"role": "ai_engineer", "skills": ["python", 3, {"x": 1}], "seniority": "senior"})
    assert (out["role"], out["skills"], out["seniority"]) == ("ai_engineer", ["python"], "senior")
    assert out["interpretation"] == [] and out["classified"] == 0
    out = normalize_output("trend", {"role": ["ai_engineer"], "skills": 3, "seniority": None})
    assert (out["role"], out["skills"], out["seniority"]) == (None, [], None)
    assert "role" not in normalize_output("trend", {"interpretation": []})


def test_financial_shape():
    assert normalize_output("financial", {"notes": "Note", "label": None}) == {
        "notes": ["Note"],
        "label": "indicative",
    }
    assert normalize_output("financial", {"notes": [None, "a", 3]})["notes"] == ["a", "3"]


@pytest.mark.parametrize(
    "value,expected",
    [
        ("false", False),
        ("False", False),
        ("no", False),
        (None, False),
        ("true", True),
        (" TRUE ", True),
        ("yes", True),
        ("ja", True),  # Dutch "yes" is deliberately kept as an alias
        (1, True),
        (0, False),
        (True, True),
    ],
)
def test_validation_pass_handles_string_booleans(value, expected):
    assert normalize_output("validation", {"pass": value})["pass"] is expected


def test_validation_shape():
    out = normalize_output(
        "validation",
        {
            "issues": ["text", {"code": None, "message": ["a", "b"]}],
            "needs_more_research": {"dataset": "vacancies", "role_id": None, "reason": "x"},
            "judgement": ["Sentence 1.", "Sentence 2."],
        },
    )
    assert out == {
        "pass": False,
        "issues": [{"code": "", "message": "a b"}],
        "needs_more_research": [{"dataset": "vacancies", "role_id": "", "reason": "x"}],
        "judgement": "Sentence 1. Sentence 2.",
    }


def test_orchestrator_shape():
    out = normalize_output(
        "orchestrator",
        {
            "next_steps": ["trend rerun", {"agent": "trend", "action": "rerun"}],
            "extra_research": [
                "ai_engineer",
                {"dataset": "vacancies", "role_id": "ai_engineer", "page": "2"},
                {"dataset": "tenders", "role_id": "java_developer", "page": None},
            ],
        },
    )
    assert out == {
        "next_steps": [{"agent": "trend", "action": "rerun", "reason": ""}],
        "extra_research": [
            {"dataset": "vacancies", "role_id": "ai_engineer", "page": 2},
            {"dataset": "tenders", "role_id": "java_developer", "page": 1},
        ],
    }
    assert normalize_output("orchestrator", {}) == {"next_steps": [], "extra_research": []}


def test_orchestrator_identifiers_are_strict():
    """A list or object is not an agent/dataset/role: it must never turn into a valid-looking one."""
    out = normalize_output(
        "orchestrator",
        {
            "next_steps": [{"agent": ["trend"], "action": {"x": 1}, "reason": ["a", "b"]}],
            "extra_research": [{"dataset": ["vacancies"], "role_id": {"id": "ai_engineer"}, "page": 2}],
        },
    )
    assert out["next_steps"] == [{"agent": "", "action": "", "reason": "a b"}]  # free text stays lenient
    assert out["extra_research"] == [{"dataset": "", "role_id": "", "page": 2}]


# --- strategy: the recommendations are what a human approves, so this contract is the strictest ---------------


def test_strategy_shape():
    out = normalize_output(
        "strategy",
        {
            "recommendations": [
                {"action": "no_advice"},
                "R2",
                {
                    "id": "X",
                    "action": "monitor",
                    "role_id": 5,
                    "text": None,
                    "claim_refs": "C-VAC-ai_engineer-count",
                    "source_ids": [{"id": "S-VAC-role.ai_engineer"}, "S-VAC-role.ai_engineer"],
                },
            ],
            "rationale": None,
            "sources": None,
            "confidence": " High ",
        },
    )
    assert out["recommendations"] == [
        {
            "action": "no_advice",
            "role_id": None,
            "to_role_id": None,
            "text": NO_ADVICE_TEXT,
            "claim_refs": [],
            "id": "R1",
            "source_ids": [],
        },
        {
            "action": "monitor",
            "role_id": "5",  # a wrong role stays visible, so the post-check rejects it
            "to_role_id": None,
            "text": "",
            "claim_refs": ["C-VAC-ai_engineer-count"],
            "id": "R2",  # ids are assigned here, whatever the model returned ("X")
            "source_ids": ['{"id": "S-VAC-role.ai_engineer"}', "S-VAC-role.ai_engineer"],
        },
    ]
    assert (out["rationale"], out["sources"], out["confidence"]) == ("", [], "high")


def test_strategy_drops_keys_that_no_check_looks_at():
    out = normalize_output(
        "strategy",
        {"recommendations": [{"action": "monitor", "text": "x", "claim_refs": ["C-1"], "bonus": "Hire 500!"}]},
    )
    assert "bonus" not in out["recommendations"][0]


def test_strategy_of_nothing_is_an_empty_advice():
    assert normalize_output("strategy", {}) == {
        "recommendations": [],
        "rationale": "",
        "sources": [],
        "confidence": "low",
    }


def test_strategy_keeps_the_key_order_of_the_offline_strategy():
    """Well-formed advice passes through unchanged, key order included (identical report JSON)."""
    good = {
        "recommendations": [
            {
                "action": "monitor",
                "role_id": "ai_engineer",
                "to_role_id": None,
                "text": "t",
                "claim_refs": ["C-1"],
                "id": "R1",
                "source_ids": ["S-1"],
            }
        ],
        "rationale": "r",
        "sources": ["S-1"],
        "confidence": "medium",
    }
    out = normalize_output("strategy", copy.deepcopy(good))
    assert out == good and list(out["recommendations"][0]) == list(good["recommendations"][0])


@pytest.mark.parametrize(
    "value,expected",
    [
        (None, "low"),
        ("very high", "low"),
        (3, "low"),
        ({"level": "high"}, "low"),
        (" Medium ", "medium"),
        (["high"], "high"),
    ],
)
def test_strategy_confidence_is_low_medium_or_high(value, expected):
    assert normalize_output("strategy", {"confidence": value})["confidence"] == expected


def test_strategy_recommendations_as_a_single_object():
    one = normalize_output("strategy", {"recommendations": {"action": "monitor", "text": "x"}})
    assert [r["action"] for r in one["recommendations"]] == ["monitor"]
    # an object keyed by id is not a recommendation: kept as one invalid item for the post-check to reject
    keyed = normalize_output("strategy", {"recommendations": {"R1": {"action": "monitor"}}})
    assert keyed["recommendations"][0]["action"] == "" and keyed["recommendations"][0]["claim_refs"] == []


def test_strategy_coerces_every_field_of_every_recommendation():
    advice = normalize_output(
        "strategy",
        {
            "recommendations": [
                "R1",
                None,
                {
                    "id": "X",
                    "action": "hire",
                    "role_id": "ai_engineer",
                    "text": None,
                    "claim_refs": "C-VAC-ai_engineer-growth",
                    "source_ids": [{"id": "S-1"}, None, " S-2 ", ""],
                },
                {"action": None, "role_id": 7, "text": ["Sentence one.", "Sentence two."], "claim_refs": None},
            ],
            "rationale": None,
            "confidence": "High",
        },
    )
    first, second = advice["recommendations"]
    assert (first["id"], second["id"]) == ("R1", "R2")
    assert first["text"] == "" and first["claim_refs"] == ["C-VAC-ai_engineer-growth"]
    assert len(first["source_ids"]) == 2 and "S-2" in first["source_ids"]
    assert all(isinstance(s, str) for s in first["source_ids"])
    assert second["action"] == "" and second["role_id"] == "7" and second["to_role_id"] is None
    assert second["text"] == "Sentence one. Sentence two." and second["claim_refs"] == [] and second["source_ids"] == []
    assert advice["rationale"] == "" and advice["confidence"] == "high"


# --- statements -----------------------------------------------------------------------------------------------


def test_statements_keep_only_objects_with_text_and_references():
    out = normalize_statements(
        [
            "loose text",
            None,
            {"text": None, "claim_refs": "C-VAC-ai_engineer-count"},
            {"text": "ok", "claim_refs": [{"id": 1}, None]},
        ]
    )
    assert len(out) == 2
    assert out[0] == {"text": "", "claim_refs": ["C-VAC-ai_engineer-count"]}
    assert out[1]["text"] == "ok" and len(out[1]["claim_refs"]) == 1
    assert all(isinstance(r, str) for s in out for r in s["claim_refs"])
    assert normalize_statements({"text": "x", "claim_refs": []}) == [{"text": "x", "claim_refs": []}]
    assert normalize_statements(None) == []
