from app.services.explanation_generator import ExplanationGenerator


def test_rating_tiers():
    generator = ExplanationGenerator()
    assert generator._rating_to_tier(None)[0] == "unknown"
    assert generator._rating_to_tier(900)[0] == "tier1_beginner"
    assert generator._rating_to_tier(1200)[0] == "tier2_novice"
    assert generator._rating_to_tier(1500)[0] == "tier3_intermediate"
    assert generator._rating_to_tier(2000)[0] == "tier4_advanced"


def test_template_level_mapping():
    generator = ExplanationGenerator()
    assert generator._rating_to_template_level(None) is None
    assert generator._rating_to_template_level(900) == "beginner"
    assert generator._rating_to_template_level(1500) == "intermediate"
    assert generator._rating_to_template_level(2000) == "advanced"


def test_llm_fallback(monkeypatch):
    def _fail_post(*_args, **_kwargs):
        raise RuntimeError("LLM down")

    monkeypatch.setattr("app.services.explanation_generator.requests.post", _fail_post)

    generator = ExplanationGenerator()
    generator.llm_enabled = True

    explanation, source = generator.generate_explanation(
        position_fen="8/8/8/8/8/8/8/8 w - - 0 1",
        move="Bd1",
        patterns=[],
        evaluation_delta=-2.5,
        move_quality="blunder",
        evaluation=-2.0,
        best_move="Bc4",
        alternatives=[],
        pv=[],
        avg_elo=1200,
        material_balance={"white": 0, "black": 0, "diff": 0},
        material_change={"captured_piece": None, "captured_value": 0, "captured_color": None},
    )

    assert source == "template"
    assert "Bd1" in explanation

