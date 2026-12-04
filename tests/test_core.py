import pytest
from core import Budget, BudgetExceeded, Memory, check_report, evaluate_report

def test_budget_priority_and_per_agent_caps():
    b = Budget(5000, {"researcher": 3000}, max_calls=1)
    b.charge("researcher:T1", 5000)
    with pytest.raises(BudgetExceeded) as exc:
        b.check("researcher:T1")
    assert exc.value.scope == "total"
    b2 = Budget(100000, {"researcher": 3000})
    b2.charge("researcher:T1", 3000)
    with pytest.raises(BudgetExceeded):
        b2.check("researcher:T1")
    b2.check("researcher:T2")

def test_charge_rejects_bool_and_negative():
    b = Budget(1000)
    for value in (True, -1, 2.5, "20"):
        with pytest.raises(ValueError):
            b.charge("writer", value)

def test_memory_deduplicates_canonical_source_and_quote():
    m = Memory()
    assert m.add({"claim":"A claim", "quote":"A useful quote", "url":"http://www.example.com/a/?utm_source=x"}) == "N1"
    assert m.add({"claim":"A claim", "quote":" A   USEFUL quote ", "url":"https://example.com/a"}) is None
    assert len(m.source_list()) == 1

def test_report_statuses_and_eval_gate():
    sources = {"S1": {"quotes": ["The waggle run signals distance to food."]}}
    report = "The waggle run signals distance to food [S1].\nA sentence without a citation."
    result = check_report(report, sources)
    assert [x["status"] for x in result["sentences"]] == ["ok", "uncited"]
    assert result["ok"] is False
    assert evaluate_report(result, 0.7)["passed"] is False
