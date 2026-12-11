"""Tests for the unused-produced-field lint check, incl. escalation policy consumption."""

from agent_blueprint.ir.compiler import compile_blueprint
from agent_blueprint.linting import lint_blueprint
from agent_blueprint.models.blueprint import BlueprintSpec


def lint(raw: dict):
    spec = BlueprintSpec.model_validate(raw)
    return [
        f
        for f in lint_blueprint(spec, compile_blueprint(spec))
        if f.code == "unused-produced-field"
    ]


def _base(produces: list[str], extra: dict | None = None) -> dict:
    raw = {
        "blueprint": {"name": "escalation-lint"},
        "state": {
            "fields": {
                "messages": {"type": "list[message]", "reducer": "append"},
                "confidence": {"type": "number", "nullable": True},
                "unused_flag": {"type": "string", "nullable": True},
            }
        },
        "graph": {
            "entry_point": "router",
            "nodes": {
                "router": {"type": "function"},
                "answer": {"type": "function"},
                "esc": {"type": "function"},
            },
            "edges": [
                {"from": "router", "to": "answer"},
                {"from": "answer", "to": "END"},
                {"from": "esc", "to": "END"},
            ],
        },
        "contracts": {
            "nodes": {
                "router": {"produces": produces},
            }
        },
    }
    if extra:
        raw.update(extra)
    return raw


class TestUnusedProducedFieldEscalation:
    def test_confidence_consumed_when_escalation_policy_is_active(self) -> None:
        findings = lint(
            _base(
                ["confidence"],
                extra={
                    "policies": {
                        "escalation": {
                            "on_low_confidence": "esc",
                            "confidence_threshold": 0.7,
                        }
                    }
                },
            )
        )
        assert findings == []

    def test_confidence_consumed_when_escalation_threshold_is_zero(self) -> None:
        findings = lint(
            _base(
                ["confidence"],
                extra={
                    "policies": {
                        "escalation": {
                            "on_low_confidence": "esc",
                            "confidence_threshold": 0.0,
                        }
                    }
                },
            )
        )
        assert findings == []

    def test_confidence_still_flagged_without_escalation_policy(self) -> None:
        findings = lint(_base(["confidence"]))
        assert len(findings) == 1
        assert "confidence" in findings[0].message

    def test_confidence_still_flagged_when_escalation_missing_threshold(self) -> None:
        findings = lint(
            _base(
                ["confidence"],
                extra={"policies": {"escalation": {"on_low_confidence": "esc"}}},
            )
        )
        assert len(findings) == 1
        assert "confidence" in findings[0].message

    def test_confidence_still_flagged_when_escalation_missing_target(self) -> None:
        findings = lint(
            _base(
                ["confidence"],
                extra={"policies": {"escalation": {"confidence_threshold": 0.7}}},
            )
        )
        assert len(findings) == 1
        assert "confidence" in findings[0].message

    def test_unrelated_produced_field_still_flagged_with_escalation_policy(self) -> None:
        findings = lint(
            _base(
                ["confidence", "unused_flag"],
                extra={
                    "policies": {
                        "escalation": {
                            "on_low_confidence": "esc",
                            "confidence_threshold": 0.7,
                        }
                    }
                },
            )
        )
        assert len(findings) == 1
        assert "unused_flag" in findings[0].message
