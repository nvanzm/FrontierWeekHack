"""
Robustness of qradar_core against LLM output that is valid JSON with the WRONG SHAPE (strings instead of objects,
dicts or ints inside ID lists, a single dict where a list is expected, null instead of text, ...).
Every malformed input must give issues or errors, never an exception. Fake data only; no network.
"""

import copy
import json
from collections import Counter
from types import SimpleNamespace

import pytest

import qradar_core as T


def _rec(rid, title, company="Demo Bank N.V.", location="Utrecht", posted="2026-10-01"):
    raw = {"id": rid, "title": title, "company": company, "location": location, "posted": posted,
           "description": ""}
    return T.ingest_record(raw, "vacancies", "test")[0]


@pytest.fixture(scope="module")
def full_ctx():
    ctx = T.RunContext(data_mode="mock")
    for page in (1, 2, 3):
        for role in ctx.taxonomy.roles.values():
            ctx.call_tool("search_vacancies", {"query": role["label"], "page": page})
            ctx.call_tool("search_tenders", {"keyword_or_cpv": role["label"], "page": page})
    for kind in T.DATASETS:
        ctx.call_tool("compute_demand_stats", {"dataset": kind})
    ctx.call_tool("estimate_margin", {"role_id": "ai_engineer"})
    return ctx


@pytest.fixture()
def claims(full_ctx):
    return copy.deepcopy(full_ctx.latest_claims["vacancies"] + full_ctx.latest_claims["tenders"]
                         + full_ctx.financial["ai_engineer"]["claims"])


def _claim(claims, claim_id):
    return next(c for c in claims if c["claim_id"] == claim_id)


def _good_rec(claims, **override):
    growth = _claim(claims, "C-VAC-ai_engineer-growth")
    rec = {"id": "R1", "action": "hire", "role_id": "ai_engineer",
           "text": f"Hire AI Engineers: share rose {T.fmt_num(growth['value'])}%.",
           "claim_refs": [growth["claim_id"]], "source_ids": list(growth["source_ids"])}
    rec.update(override)
    return rec


def _codes(result, key=None):
    return [i["code"] for i in result["issues"] if key is None or key in i]


# --- _dataset and tools called with a list dataset -------------------------------------------------

@pytest.mark.parametrize("value", [["vacancies", "tenders"], {"name": "vacancies"}, 7, True, []])
def test_dataset_raises_value_error_for_non_text(value):
    with pytest.raises(ValueError, match="never combined"):
        T.parse_dataset(value)


def test_dataset_keeps_defaults_and_aliases():
    assert T.parse_dataset(None) == T.parse_dataset("") == "vacancies"
    # Dutch aliases are deliberately still accepted ("inhuuropdrachten", "vacatures")
    assert T.parse_dataset("Inhuuropdrachten") == T.parse_dataset("TENDERS") == "tenders"
    assert T.parse_dataset("vacatures") == "vacancies"


@pytest.mark.parametrize("tool, extra", [("dedupe", {}), ("get_unclassified", {}), ("compute_demand_stats", {}),
                                         ("submit_classifications", {"items": []})])
def test_tools_called_with_a_list_dataset_return_the_clean_error(tool, extra):
    ctx = T.RunContext(data_mode="mock")
    res = ctx.call_tool(tool, {"dataset": ["vacancies", "tenders"], **extra}, agent="trend")
    assert "never combined" in res["error"] and "AttributeError" not in res["error"]
    assert ctx.tool_calls[-1]["error"] == res["error"] and not ctx.latest_stats
    with pytest.raises(ValueError):   # what deploy's _dataset_of() catches when it re-reads the logged call
        T.parse_dataset(ctx.tool_calls[-1]["args"]["dataset"])


@pytest.mark.parametrize("args", [["vacancies"], "vacancies", 5])
def test_call_tool_with_non_object_arguments_returns_an_error(args):
    ctx = T.RunContext(data_mode="mock")
    res = ctx.call_tool("dedupe", args, agent="research")
    assert "expected a JSON object" in res["error"]
    assert ctx.tool_calls == []


def test_foundry_loop_returns_the_clean_dataset_error_to_the_model():
    from qradar_core import agents as A

    def reply(output=(), text=""):
        return SimpleNamespace(output=list(output), output_text=text,
                               usage=SimpleNamespace(input_tokens=1, output_tokens=1))

    bad_call = SimpleNamespace(type="function_call", name="compute_demand_stats", call_id="c1",
                               arguments=json.dumps({"dataset": ["vacancies", "tenders"]}))
    script = [reply([bad_call]), reply(text=json.dumps({"interpretation": [], "uncertainty_notes": [],
                                                        "classified": 0}))]
    responses = SimpleNamespace(calls=[])

    def create(**kwargs):
        responses.calls.append(kwargs)
        return script.pop(0) if script else reply(text="{}")

    responses.create = create
    runner = A.AgentRunner("offline")
    runner.backend = "foundry"
    runner._openai = SimpleNamespace(responses=responses, conversations=SimpleNamespace(
        create=lambda: SimpleNamespace(id="conv-1"), delete=lambda conversation_id: None))
    runner.run(A.AGENTS["trend"], {"datasets": list(T.DATASETS)}, T.RunContext(data_mode="mock"))
    output = json.loads(responses.calls[1]["input"][0]["output"])
    assert "never combined" in output["error"]


# --- submit_classifications -------------------------------------------------------------------------

def _unclassified_ctx():
    ctx = T.RunContext(data_mode="mock")
    ctx.store["vacancies"]["V-1"] = _rec("V-1", "Data Wizard")
    ctx.store["vacancies"]["V-2"] = _rec("V-2", "Digital Jack-of-all-trades", company="Demo Zorg")
    return ctx


@pytest.mark.parametrize("item, reason", [
    ("V-1", "not an object"),
    (7, "not an object"),
    (None, "not an object"),
    ({"id": "V-1", "role": ["ai_engineer"], "skills": []}, "role must"),
    ({"id": "V-1", "role": {"id": "ai_engineer"}}, "role must"),
    ({"id": "V-1", "role": 3}, "role must"),
    ({"id": "V-1", "skills": []}, "role must"),                        # role missing
    ({"id": "V-1", "role": "ai_engineer", "skills": "python"}, "skills must"),
    ({"id": "V-1", "role": "ai_engineer", "skills": [{"id": "python"}]}, "skills must"),
    ({"id": "V-1", "role": "ai_engineer", "skills": ["python", 3]}, "skills must"),
    ({"id": ["V-1"], "role": "ai_engineer"}, "unknown record ID"),
])
def test_submit_classifications_rejects_malformed_items(item, reason):
    ctx = _unclassified_ctx()
    res = ctx.call_tool("submit_classifications", {"dataset": "vacancies", "items": [item]}, agent="trend")
    assert "error" not in res
    assert res["accepted"] == 0 and reason in res["rejected"][0]["reason"]
    assert ctx.llm_class == {}


def test_submit_classifications_keeps_valid_items_in_a_mixed_batch():
    ctx = _unclassified_ctx()
    res = ctx.call_tool("submit_classifications", {"dataset": "vacancies", "items": [
        "V-2", {"id": "V-1", "role": "ai_engineer", "skills": ["python"]}, {"id": "V-2", "role": None}]},
        agent="trend")
    assert res["accepted"] == 1 and len(res["rejected"]) == 2
    assert ctx.llm_class["V-1"]["role"] == "ai_engineer" and "V-2" not in ctx.llm_class


@pytest.mark.parametrize("items, accepted", [({"id": "V-1", "role": "unclassifiable"}, 1), (5, 0), ("V-1", 0)])
def test_submit_classifications_with_a_single_item_instead_of_a_list(items, accepted):
    ctx = _unclassified_ctx()
    res = ctx.call_tool("submit_classifications", {"dataset": "vacancies", "items": items}, agent="trend")
    assert "error" not in res and res["accepted"] == accepted and len(res["rejected"]) == 1 - accepted


# --- validate_layer1: statements ----------------------------------------------------------------------

def test_layer1_flags_non_dict_statements_instead_of_crashing(full_ctx, claims):
    result = T.validate_layer1(full_ctx, claims, ["Strong growth for AI Engineer.", 42, None, ["x"]])
    invalid = [i for i in result["issues"] if i["code"] == "statement_invalid"]
    assert [i["statement"] for i in invalid] == [0, 1, 2, 3]
    assert all(i["severity"] == "error" for i in invalid) and not result["pass"]


def test_layer1_accepts_a_single_statement_dict(full_ctx, claims):
    count = _claim(claims, "C-VAC-ai_engineer-count")
    statement = {"text": f"AI Engineer: {T.fmt_num(count['value'])} vacancies.", "claim_refs": [count["claim_id"]]}
    result = T.validate_layer1(full_ctx, claims, statement)
    assert result["checks"]["statements_valid"] == 1 and _codes(result, "statement") == []
    single_text = T.validate_layer1(full_ctx, claims, "Strong growth")
    assert [i["statement"] for i in single_text["issues"] if i["code"] == "statement_invalid"] == [0]


@pytest.mark.parametrize("refs", [[{"id": "C-VAC-ai_engineer-count"}], [7], 7, {"claim_id": "C-VAC-x"}, [None]])
def test_layer1_statement_with_non_str_claim_refs_is_unknown(full_ctx, claims, refs):
    result = T.validate_layer1(full_ctx, claims, [{"text": "See claim.", "claim_refs": refs}])
    assert _codes(result, "statement") == ["statement_unknown_claim"]


@pytest.mark.parametrize("text, codes", [(None, []), ({"t": "no numbers"}, []), (["Growth 999%"], ["ungrounded_number"]),
                                         (999, ["ungrounded_number"])])
def test_layer1_statement_text_of_the_wrong_type(full_ctx, claims, text, codes):
    result = T.validate_layer1(full_ctx, claims, [{"text": text, "claim_refs": ["C-VAC-ai_engineer-count"]}])
    assert _codes(result, "statement") == codes


# --- validate_layer1: claims ---------------------------------------------------------------------------

def test_layer1_flags_malformed_claims_instead_of_crashing(full_ctx, claims):
    broken = copy.deepcopy(claims[:4])
    broken[0]["source_ids"] = [{"id": broken[0]["source_ids"][0]}]   # dict inside an ID list
    broken[1]["source_ids"] = 5                                       # int instead of a list
    broken[2]["value"] = "many"                                       # text instead of a number
    broken[3]["claim_id"] = ["C-VAC-x"]                               # unhashable claim ID
    statements = [{"text": "See claim.", "claim_refs": [{"x": 1}]}, "loose"]
    result = T.validate_layer1(full_ctx, claims + broken + ["claim as text", 12, None], statements)
    assert Counter(_codes(result))["claim_invalid"] == 4
    found = {(i.get("claim_id"), i["code"]) for i in result["issues"]}
    assert (broken[0]["claim_id"], "unknown_source") in found
    assert (broken[1]["claim_id"], "unknown_source") in found
    assert (broken[2]["claim_id"], "claim_value_mismatch") in found
    assert result["checks"]["claims_valid"] == len(claims)
    assert result["checks"]["claims_checked"] == len(claims) + 7
    # deploy builds sets from these fields: they must stay hashable
    assert {i.get("claim_id") for i in result["issues"]} and {i.get("statement") for i in result["issues"]}


def test_layer1_survives_wrongly_typed_claim_fields(full_ctx, claims):
    fin_claims = [c for c in claims if c["dataset"] == "financial"]
    fin = dict(fin_claims[0], label=7)
    fin_growth = dict(fin_claims[1], metric="growth_pct")
    growth = copy.deepcopy(_claim(claims, "C-VAC-ai_engineer-growth"))
    del growth["subject"]
    result = T.validate_layer1(full_ctx, [fin, fin_growth, growth])
    codes = {i["claim_id"]: i["code"] for i in result["issues"] if i.get("claim_id")}
    assert codes == {fin["claim_id"]: "financial_label_missing", fin_growth["claim_id"]: "sample_too_small",
                     growth["claim_id"]: "sample_too_small"}


@pytest.mark.parametrize("claims_arg", [None, {"claim_id": "C-VAC-x", "dataset": "vacancies"}, "text"])
def test_layer1_accepts_claims_that_are_not_a_list(full_ctx, claims_arg):
    result = T.validate_layer1(full_ctx, claims_arg)
    assert result["checks"].get("claims_checked", 0) == (0 if claims_arg is None else 1)


# --- validate_advice / SourceRegistry ------------------------------------------------------------------

def test_source_registry_treats_non_str_ids_as_unknown(full_ctx):
    registry = T.SourceRegistry(full_ctx, {k: full_ctx.latest_stats[k] for k in T.DATASETS}, {})
    for bad in ({"id": "S-VAC-role.ai_engineer"}, ["S-VAC-role.ai_engineer"], 7, None, 1.5, True):
        assert registry.exists(bad) is False
    assert registry.exists("S-VAC-role.ai_engineer")


def test_advice_baseline_recommendation_is_valid(full_ctx, claims):
    assert T.validate_advice(full_ctx, {"recommendations": [_good_rec(claims)], "rationale": ""},
                             claims)["valid_ids"] == ["R1"]


@pytest.mark.parametrize("override, code", [
    ({"source_ids": [{"id": "S-VAC-role.ai_engineer"}]}, "unknown_source"),
    ({"source_ids": [7, None]}, "unknown_source"),
    ({"source_ids": {"id": "S-VAC-role.ai_engineer"}}, "unknown_source"),
    ({"claim_refs": [{"claim_id": "C-VAC-ai_engineer-growth"}]}, "advice_unknown_claim"),
    ({"claim_refs": [7]}, "advice_unknown_claim"),
    ({"claim_refs": 7}, "advice_unknown_claim"),
    ({"text": 2500}, "ungrounded_number"),
    ({"text": ["Hire 2500 AI Engineers."]}, "ungrounded_number"),
])
def test_advice_with_wrongly_typed_fields_gives_issues(full_ctx, claims, override, code):
    result = T.validate_advice(full_ctx, {"recommendations": [_good_rec(claims, **override)], "rationale": ""},
                               claims)
    assert code in _codes(result) and result["valid_ids"] == [] and not result["pass"]


def test_advice_non_dict_recommendations_become_issues(full_ctx, claims):
    recs = ["Hire AI Engineers", 5, None, ["x"], _good_rec(claims)]
    result = T.validate_advice(full_ctx, {"recommendations": recs, "rationale": ""}, claims)
    assert Counter(_codes(result)) == Counter({"advice_invalid": 4})
    assert result["valid_ids"] == ["R1"] and result["n_recommendations"] == 5
    assert set(result["valid_ids"])   # deploy builds a set from valid_ids


def test_advice_single_recommendation_dict_is_wrapped(full_ctx, claims):
    result = T.validate_advice(full_ctx, {"recommendations": _good_rec(claims), "rationale": ""}, claims)
    assert result["valid_ids"] == ["R1"] and result["n_recommendations"] == 1


@pytest.mark.parametrize("advice", [None, [], "no advice", 7])
def test_advice_that_is_not_an_object_does_not_crash(full_ctx, claims, advice):
    result = T.validate_advice(full_ctx, advice, claims)
    # An answer without a single usable recommendation is never "checked and fine"
    assert result["n_valid"] == 0 and result["pass"] is False


def test_advice_missing_or_null_text_counts_as_empty(full_ctx, claims):
    count = _claim(claims, "C-VAC-ai_engineer-count")
    monitor = {"id": "R1", "action": "monitor", "role_id": "ai_engineer", "claim_refs": [count["claim_id"]],
               "source_ids": count["source_ids"][:1]}
    recs = [monitor, dict(monitor, id="R2", text=None), {"id": "R3", "action": "no_advice", "claim_refs": None},
            {"id": "R4", "action": "no_advice", "text": None, "claim_refs": [], "source_ids": None}]
    result = T.validate_advice(full_ctx, {"recommendations": recs, "rationale": None}, claims)
    # monitor/hire/upskill need a text; 'no_advice' does not (the report supplies a default text)
    assert result["valid_ids"] == ["R3", "R4"] and not result["pass"]
    assert _codes(result).count("advice_no_text") == 2


@pytest.mark.parametrize("rationale, flagged", [(None, False), (["insufficient data"], False),
                                                (["Growth 2500%"], True), (2500, True)])
def test_advice_rationale_of_the_wrong_type(full_ctx, claims, rationale, flagged):
    result = T.validate_advice(full_ctx, {"recommendations": [_good_rec(claims)], "rationale": rationale}, claims)
    assert any(i.get("recommendation") == "rationale" for i in result["issues"]) is flagged
    assert result["valid_ids"] == ["R1"]


def test_advice_ignores_malformed_entries_in_the_claim_list(full_ctx, claims):
    noisy = claims + ["text", None, {"claim_id": ["C-VAC-x"]}, {"dataset": "financial", "subject": {"x": 1}}]
    result = T.validate_advice(full_ctx, {"recommendations": [_good_rec(claims)], "rationale": ""}, noisy)
    assert result["valid_ids"] == ["R1"]


# --- number guard -----------------------------------------------------------------------------------------

def test_allowed_numbers_ignores_non_numeric_values():
    claims = [
        {"value": 12.5, "n": "47", "ci95": 3, "inputs": ["x"]},
        {"value": float("nan"), "n": float("inf"), "ci95": "1 to 2", "inputs": "not a dict"},
        {"value": True, "n": 10 ** 400, "ci95": [None, "x", 4], "inputs": {"a": 2, "b": "c", "d": None}},
        "not a claim", None, 5,
    ]
    allowed = T.allowed_numbers(claims, [95.0, "abc", None])
    assert allowed == [95.0, 12.5, 3.0, 4.0, 2.0]
    assert T.ungrounded_numbers("Growth 12.5% and 4 roles (95%-CI).", allowed) == []
    assert T.ungrounded_numbers(["Hire 77 consultants."], allowed) == ["77"]
    assert T.ungrounded_numbers(77, allowed) == ["77"]
    assert T.ungrounded_numbers(None, allowed) == []


@pytest.mark.parametrize("a, b, same", [("many", 1.0, False), ([1], 1.0, False), ({"v": 1}, 1.0, False),
                                        (10 ** 400, 1.0, False), (2.0, 2, True), (None, None, True),
                                        (None, 0, False)],
                         ids=["text", "list", "dict", "huge-int", "equal", "both-none", "one-none"])
def test_same_value_never_raises(a, b, same):
    assert T.same_value(a, b) is same
