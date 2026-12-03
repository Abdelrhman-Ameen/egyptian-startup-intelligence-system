import pytest

from src.rag_chat.simulation_text import extend_cash_impact, resume_cash_impact, simulate_cash_impact


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("لو قللت مصاريف التسويق ٨ آلاف جنيه كل شهر، ده هيغير الكاش قد إيه؟", "يزيد 8,000 جنيه شهريًا"),
        ("لو الإيجار يبقى ١٨ ألف بدل ١٥ ألف كل شهر، السيولة هتفرق قد إيه؟", "يقل 3,000 جنيه شهريًا"),
        ("لو هعين حد مرتبه ١٨ ألف جنيه في الشهر وتكلفة التجهيزات ١٢ ألف وقت التعيين، الكاش هيتأثر إزاي؟", "-30,000 جنيه"),
        ("أنا بدفع ٤٠٠ دولار كل شهر. لو سعر الدولار زاد من ٥٠ لـ٦٠ جنيه، الكاش هيفرق كام؟", "يقل 4,000 جنيه شهريًا"),
        ("رصيد القرض ٦٠٠ ألف جنيه. لو الفايدة زادت ٢ نقطة مئوية سنويًا هتأثر على الكاش كام في الشهر؟", "يقل 1,000 جنيه شهريًا"),
        ("رصيد أول الشهر ٦٠ ألف. التحصيل ٨٥ ألف. المدفوعات ٩٠ ألف. لو قللت التسويق ٥ آلاف، رصيد آخر الشهر هيبقى كام؟", "يبقى 60,000 جنيه"),
        ("رصيد أول الشهر ٧٥ ألف جنيه. التحصيل ٩٢ ألف والمدفوعات ١٠٤ آلاف. لو قللت مصاريف التسويق ٧ آلاف جنيه من المدفوعات دي، رصيد آخر الشهر هيبقى كام؟", "يبقى 70,000 جنيه"),
    ],
)
def test_text_calculation_uses_only_relevant_inputs(question, expected):
    result = simulate_cash_impact(question)
    assert expected in result.text
    assert not result.followup


def test_percentage_asks_only_for_baseline_and_resumes_with_short_answer():
    question = "لو خفضت التسويق ٢٠٪ شهريًا، الكاش هيفرق كام؟"
    pending = simulate_cash_impact(question)
    assert "مصاريف التسويق قبل التغيير" in pending.followup
    assert not pending.text
    combined = resume_cash_impact("٣٠ ألف جنيه", [question], pending.followup)
    assert "6,000 جنيه شهريًا" in simulate_cash_impact(combined).text


def test_closing_balance_keeps_known_impact_while_asking_for_baseline():
    question = "لو قللت الإيجار ٥ آلاف جنيه في الشهر، الكاش آخر الشهر يبقى كام؟"
    partial = simulate_cash_impact(question)
    assert "5,000 جنيه" in partial.text
    assert "رصيد آخر الشهر قبل التغيير" in partial.followup
    combined = resume_cash_impact("٣٠ ألف جنيه", [question], partial.followup)
    assert "يبقى 35,000 جنيه" in simulate_cash_impact(combined).text


def test_explicit_second_change_builds_on_previous_scenario():
    first = "لو قللت التسويق ٩ آلاف جنيه شهريًا، الكاش هيزيد قد إيه؟"
    second = "طب وكمان زود المرتبات ٥ آلاف جنيه شهريًا"
    result = simulate_cash_impact(extend_cash_impact(second, [first]))
    assert "يزيد 4,000 جنيه شهريًا" in result.text


def test_public_questions_and_dated_invoice_timeline_keep_their_paths():
    assert simulate_cash_impact("هل فيه دراسة عن تأثير التضخم على السيولة في مصر؟") is None
    assert simulate_cash_impact("لو فاتورة تحصيل مارس اتأجلت لأبريل، احسب الكاش آخر كل شهر") is None
