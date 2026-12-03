"""
test_rule_severity.py — Tests for configurable severity across all ADR-002 rules.

Author: F. Andy Seidl (https://www.linkedin.com/in/faseidl/)

Copyright 2026 Blunderstone LLC

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
"""

import pytest

from check_md.models import Severity
from check_md.rules import (
    Rule1SemanticHeadings,
    Rule2BlockSeparation,
    Rule3HeadingIncrement,
    Rule4NestedCodeBlocks,
    Rule5LabelValueSequences,
    RuleDateFormatting,
    RuleDollarMathCollision,
    get_all_rules,
)

SEVERITY_VALUES = ["error", "warning", "info"]


class TestRuleSeverity:
    """Tests that all five rules honor configurable severity and default to ERROR."""

    def test_all_rules_default_severities(self) -> None:
        """ADR-002 and MD-DATE-001 default to ERROR; MD-MATH-001 defaults to WARNING."""
        rules_by_id = {rule.rule_id: rule for rule in get_all_rules()}
        assert "MD-MATH-001" in rules_by_id
        assert "MD-DATE-001" in rules_by_id
        for rule_id, rule in rules_by_id.items():
            expected = Severity.WARNING if rule_id == "MD-MATH-001" else Severity.ERROR
            assert rule.severity == expected, f"{rule_id} should default to {expected}"

    @pytest.mark.parametrize("severity_value", SEVERITY_VALUES)
    def test_rule1_emits_configured_severity(self, severity_value: str) -> None:
        """Rule 1 should attach its configured severity to emitted violations."""
        severity = Severity(severity_value)
        rule = Rule1SemanticHeadings(severity=severity)
        lines = [
            "# Title\n",
            "\n",
            "**Pseudo Heading**\n",
        ]

        violations = rule.check_file(lines)

        assert len(violations) == 1
        assert violations[0].severity == severity

    @pytest.mark.parametrize("severity_value", SEVERITY_VALUES)
    def test_rule2_emits_configured_severity(self, severity_value: str) -> None:
        """Rule 2 should attach its configured severity to emitted violations."""
        severity = Severity(severity_value)
        rule = Rule2BlockSeparation(severity=severity)
        lines = [
            "Paragraph text\n",
            "- List without blank line\n",
        ]

        violations = rule.check_file(lines)

        assert len(violations) == 1
        assert violations[0].severity == severity

    @pytest.mark.parametrize("severity_value", SEVERITY_VALUES)
    def test_rule3_heading_skip_emits_configured_severity(self, severity_value: str) -> None:
        """Rule 3 heading-skip violation should attach its configured severity."""
        severity = Severity(severity_value)
        rule = Rule3HeadingIncrement(severity=severity)
        lines = [
            "# Title\n",
            "\n",
            "### Skipped Level 2\n",
        ]

        violations = rule.check_file(lines)

        assert len(violations) == 1
        assert violations[0].severity == severity

    @pytest.mark.parametrize("severity_value", SEVERITY_VALUES)
    def test_rule3_todo_placeholder_emits_configured_severity(self, severity_value: str) -> None:
        """Rule 3 TODO placeholder violation should attach its configured severity."""
        severity = Severity(severity_value)
        rule = Rule3HeadingIncrement(severity=severity)
        lines = [
            "# Title\n",
            "\n",
            "## TODO: check-md - add missing level 2 heading\n",
        ]

        violations = rule.check_file(lines)

        assert len(violations) == 1
        assert violations[0].severity == severity

    @pytest.mark.parametrize("severity_value", SEVERITY_VALUES)
    def test_rule4_emits_configured_severity(self, severity_value: str) -> None:
        """Rule 4 should attach its configured severity to emitted violations."""
        severity = Severity(severity_value)
        rule = Rule4NestedCodeBlocks(severity=severity)
        lines = [
            "```markdown\n",
            "```python\n",
            "print('hi')\n",
            "```\n",
            "```\n",
        ]

        violations = rule.check_file(lines)

        assert len(violations) == 1
        assert violations[0].severity == severity

    @pytest.mark.parametrize("severity_value", SEVERITY_VALUES)
    def test_rule5_emits_configured_severity(self, severity_value: str) -> None:
        """Rule 5 should attach its configured severity to emitted violations."""
        severity = Severity(severity_value)
        rule = Rule5LabelValueSequences(severity=severity)
        lines = [
            "**Author:** Jane Doe\n",
            "**Date:** 2026-12-02\n",
        ]

        violations = rule.check_file(lines)

        assert len(violations) == 1
        assert violations[0].severity == severity

    @pytest.mark.parametrize("severity_value", SEVERITY_VALUES)
    def test_math_rule_emits_configured_severity(self, severity_value: str) -> None:
        """MD-MATH-001 should attach its configured severity to emitted violations."""
        severity = Severity(severity_value)
        rule = RuleDollarMathCollision(severity=severity)
        violations = rule.check_file(["Total cost: $50 USD\n"])

        assert len(violations) == 1
        assert violations[0].severity == severity

    @pytest.mark.parametrize("severity_value", SEVERITY_VALUES)
    def test_date_rule_emits_configured_severity(self, severity_value: str) -> None:
        """MD-DATE-001 should attach its configured severity to emitted violations."""
        severity = Severity(severity_value)
        rule = RuleDateFormatting(severity=severity)
        violations = rule.check_file(["**Date:** August 27, 2026\n"])

        assert len(violations) == 1
        assert violations[0].severity == severity
