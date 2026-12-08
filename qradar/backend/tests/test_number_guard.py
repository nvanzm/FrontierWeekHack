"""
Regression tests for bypasses of the number guard and the advice post-check, found by an adversarial review:
years that are really amounts, numbers hidden in ID-like tokens, headcounts built from config values,
text that contradicts the action or the claim direction, links in text, empty answers.
"""

import copy

import pytest

import qradar_core as T

# --- ungrounded_numbers ------------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "Hire 1,950 consultants.",                # thousands that look like a year
    "Hire 1.950 consultants.",                # Dutch thousands separator (still read as an amount, fallback)
    "Budget of 2000 hours.",                   # integer in the old 1900-2100 'year' range, outside 2015-2035
    "Growth of EUR-2000000.",                 # number hidden behind an ID-like token
    "Plan for FTE-500.",
    "Over ca500 people.",                     # number glued to letters
    "See 2500-10-10 for details.",           # digits that are not a real date
])
def test_numbers_that_used_to_slip_through_are_flagged(text):
    assert T.ungrounded_numbers(text, []) != []


@pytest.mark.parametrize("text", [
    "In 2026 the share rose.",             # a real year
    "Period 2026-06-01 to 2026-11-30.",     # real dates
    "See C-VAC-ai_engineer-growth and V-0019.",  # real IDs
    "Source S-VAC-role.ai_engineer, A-global.overhead_pct and TC-0012.",
])
def test_years_dates_and_real_ids_are_not_flagged(text):
    assert T.ungrounded_numbers(text, []) == []


def test_config_numbers_are_only_accepted_in_their_natural_phrasing():
    contextual = [95.0, 30.0, 15.0]
    assert T.ungrounded_numbers("(95%-CI -3 to 150)", [-3.0, 150.0], contextual=contextual) == []
    assert T.ungrounded_numbers("only at n ≥ 30", [], contextual=contextual) == []
    assert T.ungrounded_numbers("Hire 95 extra AI Engineers and 30 Data Engineers.", [], contextual=contextual) \
        == ["95", "30"]


# --- validate_advice ----------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def full_ctx():
    ctx = T.RunContext(data_mode="mock")
    for page in (1, 2, 3):
        for role in ctx.taxonomy.roles.values():
            ctx.call_tool("search_vacancies", {"query": role["label"], "page": page})
            ctx.call_tool("search_tenders", {"keyword_or_cpv": role["label"], "page": page})
    for kind in T.DATASETS:
        ctx.call_tool("compute_demand_stats", {"dataset": kind})
    return ctx


@pytest.fixture(scope="module")
def claims(full_ctx):
    return copy.deepcopy(full_ctx.latest_claims["vacancies"] + full_ctx.latest_claims["tenders"])


def _claim(claims, claim_id):
    return next(c for c in claims if c["claim_id"] == claim_id)


def _hire(claims, **override):
    g = _claim(claims, "C-VAC-ai_engineer-growth")
    rec = {"id": "R1", "action": "hire", "role_id": "ai_engineer", "to_role_id": None,
           "text": f"Hire AI Engineers: share rose {T.fmt_num(g['value'])}%.",
           "claim_refs": [g["claim_id"]], "source_ids": list(g["source_ids"])}
    rec.update(override)
    return rec


def _check(ctx, claims, *recs, rationale=""):
    return T.validate_advice(ctx, {"recommendations": list(recs), "rationale": rationale}, claims)


def _codes(result):
    return [i["code"] for i in result["issues"]]


def test_baseline_hire_is_valid(full_ctx, claims):
    assert _check(full_ctx, claims, _hire(claims))["valid_ids"] == ["R1"]


@pytest.mark.parametrize("override, code", [
    ({"text": "Hire 1,950 AI Engineers."}, "ungrounded_number"),
    ({"text": "Hire AI Engineers (budget EUR-2000000)."}, "ungrounded_number"),
    ({"text": "Hire 95 extra AI Engineers."}, "ungrounded_number"),
    ({"text": "Hire AI Engineers, see [more](http://evil.example)."}, "unsafe_markup"),
    ({"text": "Hire AI Engineers ![x](http://t.example/p.png)"}, "unsafe_markup"),
    ({"text": "Hire AI Engineers <b>now</b>."}, "unsafe_markup"),
    ({"role_id": "quantum_engineer"}, "unknown_role"),
    ({"to_role_id": "data_scientist"}, "unknown_role"),             # to_role_id only for 'upskill'
    ({"role_id": {"x": 1}}, "unknown_role"),                          # unhashable
    ({"source_ids": ["V-0001"]}, "source_not_from_claims"),          # a real record that no cited claim uses
    ({"text": "The share fell 55.5%."}, "direction_mismatch"),    # sign words must match the claim
    ({"text": "x" * 601}, "advice_too_long"),
])
def test_bypass_attempts_are_rejected(full_ctx, claims, override, code):
    result = _check(full_ctx, claims, _hire(claims, **override))
    assert code in _codes(result) and result["valid_ids"] == [] and not result["pass"]


def test_monitor_text_may_not_tell_the_reader_to_hire(full_ctx, claims):
    count = _claim(claims, "C-VAC-dotnet_developer-count")
    rec = {"id": "R1", "action": "monitor", "role_id": "dotnet_developer", "to_role_id": None,
           "text": "Hire extra .NET Developers immediately.", "claim_refs": [count["claim_id"]],
           "source_ids": list(count["source_ids"])}
    assert "action_text_mismatch" in _codes(_check(full_ctx, claims, rec))


def test_role_must_come_from_the_cited_claims(full_ctx, claims):
    count = _claim(claims, "C-VAC-dotnet_developer-count")
    rec = {"id": "R1", "action": "monitor", "role_id": "ai_engineer", "to_role_id": None, "text": "Monitor.",
           "claim_refs": [count["claim_id"]], "source_ids": list(count["source_ids"])}
    assert "role_not_in_claims" in _codes(_check(full_ctx, claims, rec))


def test_no_advice_without_claims_may_not_carry_sources_or_a_role(full_ctx, claims):
    bad = {"id": "R1", "action": "no_advice", "role_id": "ai_engineer", "source_ids": ["V-0001"],
           "text": "No advice.", "claim_refs": []}
    ok = {"id": "R2", "action": "no_advice", "role_id": None, "source_ids": [], "text": "No advice.",
          "claim_refs": []}
    result = _check(full_ctx, claims, bad, ok)
    assert result["valid_ids"] == ["R2"] and "advice_invalid" in _codes(result)


def test_an_empty_answer_never_counts_as_checked_and_fine(full_ctx, claims):
    for advice in ({}, {"recommendations": []}, {"recommendations": None}):
        result = T.validate_advice(full_ctx, advice, claims)
        assert not result["pass"] and "no_recommendations" in _codes(result)


def test_duplicate_recommendations_and_the_cap_of_ten(full_ctx, claims):
    twin = _hire(claims, id="R2")
    assert "duplicate_recommendation" in _codes(_check(full_ctx, claims, _hire(claims), twin))
    many = [_hire(claims, id=f"R{i}", role_id="ai_engineer", to_role_id=None) for i in range(1, 12)]
    assert "too_many_recommendations" in _codes(_check(full_ctx, claims, *many))


def test_an_invalid_twin_does_not_block_a_valid_recommendation(full_ctx, claims):
    broken = _hire(claims, id="R1", text="Hire 1,950 AI Engineers.")
    fine = _hire(claims, id="R2")
    assert _check(full_ctx, claims, broken, fine)["valid_ids"] == ["R2"]


def test_rationale_with_a_link_is_flagged(full_ctx, claims):
    result = _check(full_ctx, claims, _hire(claims), rationale="More at https://evil.example")
    assert any(i["code"] == "unsafe_markup" and i["recommendation"] == "rationale" for i in result["issues"])


# --- layer 1 statements and tool arguments ---------------------------------------------------------------

def test_statements_with_links_are_flagged(full_ctx, claims):
    statement = {"text": "See [here](http://evil.example).", "claim_refs": ["C-VAC-ai_engineer-growth"]}
    issues = T.validate_layer1(full_ctx, claims, [statement])["issues"]
    assert any(i["code"] == "unsafe_markup" for i in issues)


@pytest.mark.parametrize("args", [0, False, "", [], "null"])
def test_falsy_non_object_tool_arguments_get_an_error_not_defaults(args):
    ctx = T.RunContext(data_mode="mock")
    assert "expected a JSON object" in ctx.call_tool("dedupe", args)["error"]
    assert ctx.tool_calls == []


@pytest.mark.parametrize("query", [None, "", "   ", 0, ["ai"]])
def test_search_with_an_empty_or_non_text_query_is_refused(query):
    ctx = T.RunContext(data_mode="mock")
    res = ctx.call_tool("search_vacancies", {"query": query})
    assert "query must" in res["error"] and not ctx.store["vacancies"]
