"""
test_rule_math_collision.py — Tests for MD-MATH-001: Unescaped Dollar Sign Math Collisions.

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
from check_md.rules import RuleDollarMathCollision


@pytest.fixture
def rule() -> RuleDollarMathCollision:
    """Create default MD-MATH-001 rule instance."""
    return RuleDollarMathCollision()


class TestRuleMetadataAndOptions:
    """Tests for MD-MATH-001 metadata, default severity, and option initialization."""

    def test_default_metadata(self, rule: RuleDollarMathCollision) -> None:
        """Rule should expose canonical ID MD-MATH-001 and default WARNING severity."""
        assert rule.rule_id == "MD-MATH-001"
        assert rule.severity == Severity.WARNING
        assert rule.currency_detection is True
        assert rule.flavor_target == "github"

    @pytest.mark.parametrize("severity", [Severity.ERROR, Severity.WARNING, Severity.INFO])
    def test_custom_severity_attached_to_violations(self, severity: Severity) -> None:
        """Emitted violations should carry the configured severity."""
        custom_rule = RuleDollarMathCollision(severity=severity)
        violations = custom_rule.check_file(["Total cost: $50 USD"])

        assert len(violations) == 1
        assert violations[0].rule_id == "MD-MATH-001"
        assert violations[0].severity == severity
        assert violations[0].line_number == 1


class TestPatternAAmpersandCollision:
    """Tests for Pattern A: unescaped $ pairs enclosing '&'."""

    def test_currency_pair_with_ampersand_in_list_item(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Issue #18 primary example: '$1/mo & $10/yr' must be flagged."""
        lines = ["- Frictionless $1/mo & $10/yr pricing"]
        violations = rule.check_file(lines)

        assert len(violations) == 1
        assert violations[0].line_number == 1
        assert violations[0].rule_id == "MD-MATH-001"
        assert "&" in violations[0].message or "ampersand" in violations[0].message.lower()
        assert violations[0].fix_hint is not None

    def test_non_currency_pair_with_ampersand(self) -> None:
        """Pattern A should fire even when currency_detection is disabled."""
        rule = RuleDollarMathCollision(currency_detection=False)
        lines = ["Compare plans $Alpha & $Beta side by side."]
        violations = rule.check_file(lines)

        assert len(violations) == 1
        assert violations[0].line_number == 1
        assert "&" in violations[0].message or "ampersand" in violations[0].message.lower()

    def test_ampersand_collision_inside_table_row(self, rule: RuleDollarMathCollision) -> None:
        """Ampersand collision inside a Markdown table cell should be detected."""
        lines = [
            "| Tier | Pricing |",
            "|------|---------|",
            "| Pro  | $1/mo & $10/yr |",
        ]
        violations = rule.check_file(lines)

        assert len(violations) == 1
        assert violations[0].line_number == 3


class TestPatternBCurrencyDetection:
    """Tests for Pattern B: unescaped $ preceding numeric currency values."""

    @pytest.mark.parametrize(
        "line",
        [
            "Basic plan costs $10 per month.",
            "Pricing starts at $1/mo for hobbyists.",
            "Sale price is $99.99 today.",
            "Enterprise tier starts at $1,250.00 annually.",
            "Budget cap is $50k for Q4.",
            "Plans: $1/mo, $10/yr, or $99.99 lifetime.",
        ],
    )
    def test_detects_currency_patterns(
        self, rule: RuleDollarMathCollision, line: str
    ) -> None:
        """Unescaped currency patterns should produce a single violation on the line."""
        violations = rule.check_file([line])

        assert len(violations) == 1
        assert violations[0].line_number == 1
        assert violations[0].rule_id == "MD-MATH-001"

    def test_currency_detection_disabled_ignores_balanced_currency_pair(self) -> None:
        """Disabling currency_detection skips Pattern B when balanced without '&'."""
        rule = RuleDollarMathCollision(currency_detection=False)
        lines = ["Prices range from $10 to $20 depending on region."]
        violations = rule.check_file(lines)

        assert violations == []

    def test_currency_detection_disabled_still_flags_unbalanced_currency(self) -> None:
        """Even with currency_detection=False, a single unbalanced $ triggers Pattern C."""
        rule = RuleDollarMathCollision(currency_detection=False)
        lines = ["Total cost: $50 USD"]
        violations = rule.check_file(lines)

        assert len(violations) == 1
        assert violations[0].line_number == 1
        assert "unbalanced" in violations[0].message.lower()


class TestPatternCUnbalancedDelimiters:
    """Tests for Pattern C: odd count of unescaped $ in a logical prose block."""

    def test_single_unbalanced_non_currency_dollar_in_paragraph(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Single unbalanced $ in prose should be flagged."""
        lines = ["Use the $variable marker carefully in prose."]
        violations = rule.check_file(lines)

        assert len(violations) == 1
        assert violations[0].line_number == 1
        assert "unbalanced" in violations[0].message.lower()

    def test_unbalanced_dollar_in_list_item_does_not_pair_with_next_item(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Each list item is its own logical block for Pattern C balance."""
        lines = [
            "- First item mentions $alpha",
            "- Second item mentions $beta",
        ]
        violations = rule.check_file(lines)

        assert [v.line_number for v in violations] == [1, 2]

    def test_unbalanced_dollar_in_ordered_list_item(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Ordered list items are checked independently for delimiter balance."""
        lines = [
            "1. First step references $foo",
            "2. Second step references $bar",
        ]
        violations = rule.check_file(lines)

        assert [v.line_number for v in violations] == [1, 2]

    def test_unbalanced_dollar_in_table_rows_do_not_pair_across_rows(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Each table row is evaluated as its own logical block."""
        lines = [
            "| Item | Note |",
            "|------|------|",
            "| A    | Uses $foo |",
            "| B    | Uses $bar |",
        ]
        violations = rule.check_file(lines)

        assert [v.line_number for v in violations] == [3, 4]

    def test_balanced_pair_across_multiline_paragraph_passes(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Balanced non-currency $ pair split across wrapped paragraph lines should pass."""
        lines = [
            "Consider the expression $x + y",
            "= z$ in this wrapped paragraph.",
        ]
        violations = rule.check_file(lines)

        assert violations == []

    def test_unbalanced_multiline_paragraph_flags_offending_line(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Odd number of $ across a wrapped paragraph should flag the unmatched line."""
        lines = [
            "This paragraph begins normally",
            "and mentions an unmatched $token",
            "before ending without a closing delimiter.",
        ]
        violations = rule.check_file(lines)

        assert len(violations) == 1
        assert violations[0].line_number == 2

    def test_blank_line_resets_paragraph_balance(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Two separate paragraphs each with one $ must both be flagged as unbalanced."""
        lines = [
            "First paragraph with $foo.",
            "",
            "Second paragraph with $bar.",
        ]
        violations = rule.check_file(lines)

        assert [v.line_number for v in violations] == [1, 3]

    def test_heading_and_blockquote_unbalanced_dollar(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Headings and blockquotes with unbalanced $ should be flagged."""
        lines = [
            "## Pricing with $tier",
            "",
            "> Quote mentioning $token",
        ]
        violations = rule.check_file(lines)

        assert [v.line_number for v in violations] == [1, 3]


class TestLegitimateMathAndEscapes:
    """Tests that legitimate LaTeX math and escaped dollars produce zero false positives."""

    @pytest.mark.parametrize(
        "line",
        [
            "The formula is $E = mc^2$ and works cleanly.",
            "Config lookup has negligible $O(1)$ overhead.",
            "Angles satisfy $\\alpha + \\beta = \\pi$.",
            "Sum of terms: $x_1 + x_2 = y$ for all inputs.",
            "Two formulas $a + b$ and $c + d$ on one line.",
            "Inline display math $$x^2 + y^2 = z^2$$ in prose.",
            "Already escaped: \\$1/mo & \\$10/yr pricing.",
            "Single escaped currency: Total cost is \\$50 USD.",
            "Three backslashes escape the dollar: \\\\\\$10 stays literal.",
        ],
    )
    def test_valid_math_and_escaped_dollars_pass(
        self, rule: RuleDollarMathCollision, line: str
    ) -> None:
        """Valid LaTeX math and properly escaped dollar signs must not be flagged."""
        assert rule.check_file([line]) == []

    def test_multiline_display_math_block_ignored(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Multi-line $$ display math blocks (even containing '&' alignment tabs) must pass."""
        lines = [
            "Alignment matrix:",
            "",
            "$$",
            "a &= b + c \\\\",
            "d &= e + f",
            "$$",
            "",
            "Following prose is clean.",
        ]
        assert rule.check_file(lines) == []

    def test_even_backslash_parity_before_dollar_is_unescaped(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Two backslashes before $ escape the backslash itself, leaving $ unescaped."""
        lines = ["Literal backslash before currency: \\\\$10 total."]
        violations = rule.check_file(lines)

        assert len(violations) == 1
        assert violations[0].line_number == 1


class TestIgnoredEnvironments:
    """Tests that code blocks, inline code spans, and HTML regions are strictly ignored."""

    def test_fenced_backtick_code_block_ignored(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Fenced backtick code blocks with $ variables or currency must be ignored."""
        lines = [
            "```bash",
            "price=$10",
            'echo "$1/mo & $10/yr"',
            "```",
        ]
        assert rule.check_file(lines) == []

    def test_nested_four_backtick_code_block_ignored(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Outer 4-backtick block containing inner 3-backtick fences must remain ignored."""
        lines = [
            "````markdown",
            "```bash",
            "cost=$10",
            "```",
            "Still inside outer fence: $1/mo & $10/yr",
            "````",
        ]
        assert rule.check_file(lines) == []

    def test_fenced_tilde_code_block_ignored(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Tilde-fenced code blocks (~~~) must be ignored."""
        lines = [
            "~~~sh",
            "echo $HOME $10",
            "~~~",
        ]
        assert rule.check_file(lines) == []

    def test_indented_code_block_four_spaces_and_tab_ignored(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Indented code blocks after blank lines or start of file must be ignored."""
        lines = [
            "    cost=$10",
            "    echo $1/mo & $10/yr",
            "",
            "Normal paragraph.",
            "",
            "\tprice=$99",
        ]
        assert rule.check_file(lines) == []

    def test_indented_list_continuation_is_still_checked_as_prose(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """A 4-space indented continuation inside a list item is prose, not a code block."""
        lines = [
            "- Pricing summary:",
            "    Includes $1/mo & $10/yr tiers.",
        ]
        violations = rule.check_file(lines)

        assert len(violations) == 1
        assert violations[0].line_number == 2

    def test_inline_code_spans_single_and_multi_backtick_ignored(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Single- and multi-backtick inline code spans must be ignored."""
        lines = [
            "Run `cmd --cost $10 & $20` in your shell.",
            "Multi-backtick span: ``$1/mo & $10/yr`` stays verbatim.",
            "Three-backtick span wrapping double backticks: ``` ``$1 & $2`` ``` stays verbatim.",
        ]
        assert rule.check_file(lines) == []

    def test_malformed_double_backtick_span_exposing_prose_is_detected(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Per CommonMark, `` ``$1 & $2`` `` closes early and leaves $1 & $2 in prose."""
        lines = ["Broken span (`` ``$1 & $2`` ``) leaks currency into prose."]
        violations = rule.check_file(lines)

        assert len(violations) == 1
        assert violations[0].line_number == 1

    def test_inline_and_multiline_html_script_style_and_comments_ignored(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Raw HTML tags, <script>, <style>, and HTML comments must be ignored."""
        lines = [
            'Inline HTML attribute: <span data-price="$10 & $20">cost</span>.',
            "Inline script: <script>const x = '$10 & $20';</script> done.",
            "Inline style: <style>.x::after { content: '$10'; }</style> done.",
            "Inline comment: <!-- $1/mo & $10/yr --> done.",
            "<script>",
            "const price = '$10 & $20';",
            "</script>",
            "<style>",
            ".price::before { content: '$99'; }",
            "</style>",
            "<!--",
            "Commented out: $50 USD",
            "-->",
        ]
        assert rule.check_file(lines) == []


class TestIndentedFencedCodeBlocks:
    """Tests for CommonMark indented fenced code blocks inside single and nested lists."""

    def test_issue_96_minimal_repro_nested_bullet_yaml_fence(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Issue #96 repro 1: 4-space yaml fence in nested bullet list with ${{ ... }}."""
        lines = [
            "- Parent:",
            "  - Nested:",
            "    ```yaml",
            "    if: ${{ needs.release-please.outputs.releases_created == 'true' }}",
            "    ```",
        ]
        assert rule.check_file(lines) == []

    def test_issue_96_minimal_repro_ordered_bullet_bash_fence(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Issue #96 repro 2: 5-space bash fence in ordered + bullet nested list."""
        lines = [
            "1. Step one:",
            "   - Sub-step:",
            "     ```bash",
            '     --tag "${{ github.ref_name }}"',
            "     ```",
        ]
        assert rule.check_file(lines) == []

    @pytest.mark.parametrize(
        "lines",
        [
            pytest.param(
                [
                    "1. Authentication flow:",
                    "   - Redirect handling:",
                    "     - Sign-up callback:",
                    "       ```ts",
                    "       const url = `${signUpBase}?",
                    "         next=/dashboard`;",
                    "       ```",
                ],
                id="7-space-ts-template-literal",
            ),
            pytest.param(
                [
                    "- Client views:",
                    "  - Redeem view:",
                    "    ```javascript",
                    "    const selector = '#${REDEEM_VIEW_ELEMENT_IDS.userInfo}';",
                    "    ```",
                ],
                id="4-space-javascript-template-literal",
            ),
            pytest.param(
                [
                    "- Release workflow:",
                    "  - Guard publish step:",
                    "    ```yaml",
                    "    if: ${{ needs.release-please.outputs.releases_created == 'true' }}",
                    "    ```",
                ],
                id="4-space-yaml-github-actions",
            ),
            pytest.param(
                [
                    "- Form markup:",
                    "  - Code input:",
                    "    ```html",
                    "    <input",
                    '      id="${REDEEM_VIEW_ELEMENT_IDS.codeInput}"',
                    '      type="text"',
                    "    />",
                    "    ```",
                ],
                id="4-space-html-template-literal",
            ),
            pytest.param(
                [
                    "1. Tag release image:",
                    "   - Push tag:",
                    "     ```bash",
                    '     docker build --tag "${{ github.ref_name }}" .',
                    "     ```",
                ],
                id="5-space-bash-github-actions",
            ),
        ],
    )
    def test_issue_96_real_world_count_the_time_cases(
        self, rule: RuleDollarMathCollision, lines: list[str]
    ) -> None:
        """All 5 real-world count-the-time indented fence cases must produce 0 violations."""
        assert rule.check_file(lines) == []

    def test_indented_tilde_and_longer_backtick_fences_with_nested_shorter_fences(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Indented tilde and 4+ char fences must ignore nested shorter fences and '$'."""
        lines = [
            "- Examples:",
            "  - Tilde fence:",
            "    ~~~sh",
            "    echo $HOME $10",
            "    ~~~",
            "  - Longer backtick fence wrapping shorter backticks:",
            "    ````markdown",
            "    ```bash",
            "    cost=$10",
            "    ```",
            "    Still inside outer fence: $1/mo & $10/yr",
            "    ````",
            "  - Longer tilde fence wrapping shorter tildes:",
            "    ~~~~text",
            "    ~~~",
            "    Still inside outer tilde fence: $token",
            "    ~~~~",
        ]
        assert rule.check_file(lines) == []

    def test_indented_fence_after_blank_line_and_multiple_sequential_fences(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Blank lines before fences and multiple sequential fences preserve list state."""
        lines = [
            "- Parent:",
            "  - Nested item:",
            "",
            "    ```yaml",
            "    if: ${{ needs.build.outputs.ready == 'true' }}",
            "    ```",
            "",
            "    Additional explanation in the same nested list item.",
            "",
            "    ```bash",
            '    echo "${{ github.ref_name }}"',
            "    ```",
            "  - Sibling nested item:",
            "    ```ts",
            "    const key = `${prefix}_id`;",
            "    ```",
        ]
        assert rule.check_file(lines) == []

    def test_multi_digit_ordered_list_and_tab_indented_fences(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Multi-digit ordered markers and 4-column tab stops establish list content columns."""
        lines = [
            "10. Deploy release:",
            "    ```bash",
            '    echo "${{ github.sha }}"',
            "    ```",
            "- Outer item:",
            "  - Inner item:",
            "\t```ts",
            "\tconst target = `${endpoint}/v1`;",
            "\t```",
            "1. Ordered parent:",
            "\t- Tab-indented child:",
            "\t  ```sh",
            "\t  echo $UNBALANCED",
            "\t  ```",
        ]
        assert rule.check_file(lines) == []

    def test_prose_collisions_before_between_and_after_indented_fences_detected_and_fixed(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Genuine prose '$' collisions around indented fences must still be flagged and fixed."""
        lines = [
            "- Pricing guide with $1/mo & $10/yr plans:\n",
            "  - Step 1:\n",
            "    ```yaml\n",
            "    if: ${{ needs.release-please.outputs.releases_created == 'true' }}\n",
            "    ```\n",
            "\n",
            "    Setup fee is $25 upfront.\n",
            "\n",
            "    ```bash\n",
            '    --tag "${{ github.ref_name }}"\n',
            "    ```\n",
            "  - Step 2 mentions $unbalanced token in prose.\n",
        ]
        violations = rule.check_file(lines)
        assert [v.line_number for v in violations] == [1, 7, 12]

        fixed = lines.copy()
        for violation in violations:
            fixed = rule.fix_violation(fixed, violation)

        assert fixed[0] == "- Pricing guide with \\$1/mo & \\$10/yr plans:\n"
        assert (
            fixed[3]
            == "    if: ${{ needs.release-please.outputs.releases_created == 'true' }}\n"
        )
        assert fixed[6] == "    Setup fee is \\$25 upfront.\n"
        assert fixed[9] == '    --tag "${{ github.ref_name }}"\n'
        assert fixed[11] == "  - Step 2 mentions \\$unbalanced token in prose.\n"
        assert rule.check_file(fixed) == []

    def test_top_level_four_space_indented_code_block_with_literal_backticks_does_not_open_fence(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Top-level 4-space indented code containing literal ``` must not open a fenced block."""
        lines = [
            "Intro paragraph.",
            "",
            "    ```yaml",
            "    price: $10",
            "",
            "Following paragraph costs $20 today.",
        ]
        violations = rule.check_file(lines)

        assert [v.line_number for v in violations] == [6]

    def test_list_nested_indented_code_block_ignored_while_continuation_prose_checked(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Inside a list item, container_col+4 after blank is indented code; prose is checked."""
        lines = [
            "- Item:",
            "",
            "      cost=$10",
            "",
            "    Continuation prose costs $20.",
            "",
            "      ```yaml",
            "      value=$99",
            "",
            "  Final prose costs $30.",
        ]
        violations = rule.check_file(lines)

        assert [v.line_number for v in violations] == [5, 10]

    def test_unclosed_indented_fence_closes_when_enclosing_list_exits(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """An unclosed indented fence inside a list closes when a line exits the list container."""
        lines = [
            "- Parent:",
            "  - Nested:",
            "    ```yaml",
            "    token: ${{ secrets.RELEASE_TOKEN }}",
            "",
            "## Next Section",
            "",
            "Outdented prose costs $50 today.",
        ]
        violations = rule.check_file(lines)

        assert [v.line_number for v in violations] == [8]

    def test_indented_backtick_fence_with_backtick_in_info_string_rejected(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Per CommonMark, backtick fence info strings with backticks cannot open a fence."""
        lines = [
            "- Parent:",
            "  - Nested:",
            "    ```foo`bar",
            "    Cost is $10 today.",
            "    ```",
        ]
        violations = rule.check_file(lines)

        assert [v.line_number for v in violations] == [4]

    def test_indented_fenced_code_block_with_crlf_line_endings(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Indented fenced code blocks and surrounding prose handle CRLF line endings cleanly."""
        lines = [
            "- Parent:\r\n",
            "  - Nested:\r\n",
            "    ```yaml\r\n",
            "    if: ${{ needs.release-please.outputs.releases_created == 'true' }}\r\n",
            "    ```\r\n",
            "  - Summary costs $15.\r\n",
        ]
        violations = rule.check_file(lines)
        assert [v.line_number for v in violations] == [6]

        fixed = rule.fix_violation(lines.copy(), violations[0])
        assert (
            fixed[3]
            == "    if: ${{ needs.release-please.outputs.releases_created == 'true' }}\r\n"
        )
        assert fixed[5] == "  - Summary costs \\$15.\r\n"
        assert rule.check_file(fixed) == []

    def test_commonmark_list_marker_variants_and_deep_paragraph_continuation(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Tab-after-marker, empty items, 5+ space markers, HRs, and deep wraps work per spec."""
        lines = [
            "-\tTab-separated list item:",
            "    ```yaml",
            "    key: ${{ secrets.API_KEY }}",
            "    ```",
            "-",
            "  ```bash",
            '  echo "${{ github.sha }}"',
            "  ```",
            "-     indented-start item",
            "  ```sh",
            "  echo $TOKEN",
            "  ```",
            "* * *",
            "",
            "- Paragraph item",
            "      deeply wrapped continuation without blank costs $40.",
        ]
        violations = rule.check_file(lines)

        assert [v.line_number for v in violations] == [16]


class TestFlavorTargetDialects:
    """Tests for flavor_target option ('commonmark', 'github', 'katex', 'intellij')."""

    def test_commonmark_flavor_suppresses_all_math_collision_checks(self) -> None:
        """Pure CommonMark has no math extension so MD-MATH-001 produces zero violations."""
        rule = RuleDollarMathCollision(flavor_target="commonmark")
        lines = [
            "- Frictionless $1/mo & $10/yr pricing",
            "Total cost: $50 USD",
            "Unbalanced $token here",
        ]
        assert rule.check_file(lines) == []

    def test_github_flavor_allows_space_padded_non_currency_pair(self) -> None:
        """GitHub math requires non-space inside delimiters, so '$ a $' is not math."""
        rule = RuleDollarMathCollision(flavor_target="github", currency_detection=False)
        lines = ["Symbol $ foo $ used with spaces."]
        assert rule.check_file(lines) == []

    @pytest.mark.parametrize("flavor", ["katex", "intellij"])
    def test_strict_flavors_flag_space_padded_dollar_pairs(self, flavor: str) -> None:
        """Strict TeX parsers (katex/intellij) flag space-padded $ pairs as math collisions."""
        rule = RuleDollarMathCollision(flavor_target=flavor, currency_detection=False)
        lines = ["Symbol $ foo $ used with spaces."]
        violations = rule.check_file(lines)

        assert len(violations) == 1
        assert violations[0].line_number == 1


class TestAutoFix:
    """Tests for MD-MATH-001 fix_violation() auto-fix behavior."""

    def test_fix_currency_pair_with_ampersand_escapes_both_dollars(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Issue #18 primary example should escape both '$' delimiters."""
        lines = ["- Frictionless $1/mo & $10/yr pricing\n"]
        violations = rule.check_file(lines)
        assert len(violations) == 1

        fixed = rule.fix_violation(lines.copy(), violations[0])
        assert fixed == ["- Frictionless \\$1/mo & \\$10/yr pricing\n"]
        assert rule.check_file(fixed) == []

    def test_fix_single_unbalanced_currency(self, rule: RuleDollarMathCollision) -> None:
        """Single currency '$' should be escaped to '\\$'."""
        lines = ["Total cost: $50 USD\n"]
        violations = rule.check_file(lines)
        assert len(violations) == 1

        fixed = rule.fix_violation(lines.copy(), violations[0])
        assert fixed == ["Total cost: \\$50 USD\n"]
        assert rule.check_file(fixed) == []

    def test_fix_multiple_currency_tokens_on_same_line(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """All currency '$' tokens on a line should be escaped together."""
        lines = ["Plans: $1/mo, $10/yr, or $99.99 lifetime.\n"]
        violations = rule.check_file(lines)
        assert len(violations) == 1

        fixed = rule.fix_violation(lines.copy(), violations[0])
        assert fixed == ["Plans: \\$1/mo, \\$10/yr, or \\$99.99 lifetime.\n"]
        assert rule.check_file(fixed) == []

    def test_fix_mixed_prose_currency_inline_code_and_valid_math(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Auto-fix should escape prose currency while preserving inline code and valid math."""
        lines = ["Pay $10 for `$5` when $x = 1$.\n"]
        violations = rule.check_file(lines)
        assert len(violations) == 1

        fixed = rule.fix_violation(lines.copy(), violations[0])
        assert fixed == ["Pay \\$10 for `$5` when $x = 1$.\n"]
        assert rule.check_file(fixed) == []

    def test_fix_non_currency_ampersand_collision(self) -> None:
        """Pattern A non-currency '$Alpha & $Beta' should escape both delimiters."""
        rule = RuleDollarMathCollision(currency_detection=False)
        lines = ["Compare plans $Alpha & $Beta side by side.\n"]
        violations = rule.check_file(lines)
        assert len(violations) == 1

        fixed = rule.fix_violation(lines.copy(), violations[0])
        assert fixed == ["Compare plans \\$Alpha & \\$Beta side by side.\n"]
        assert rule.check_file(fixed) == []

    def test_fix_non_currency_unbalanced_dollar(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Pattern C unbalanced non-currency '$' should be escaped cleanly."""
        lines = ["Use the $variable marker carefully.\n"]
        violations = rule.check_file(lines)
        assert len(violations) == 1

        fixed = rule.fix_violation(lines.copy(), violations[0])
        assert fixed == ["Use the \\$variable marker carefully.\n"]
        assert rule.check_file(fixed) == []

    def test_fix_strict_flavor_space_padded_pair(self) -> None:
        """Strict flavor space-padded pair '$ foo $' should escape both delimiters."""
        rule = RuleDollarMathCollision(flavor_target="katex", currency_detection=False)
        lines = ["Symbol $ foo $ used with spaces.\n"]
        violations = rule.check_file(lines)
        assert len(violations) == 1

        fixed = rule.fix_violation(lines.copy(), violations[0])
        assert fixed == ["Symbol \\$ foo \\$ used with spaces.\n"]
        assert rule.check_file(fixed) == []

    def test_fix_preserves_already_escaped_and_handles_even_backslash_parity(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Already-escaped '\\$' stays untouched while '\\\\$10' becomes '\\\\\\$10'."""
        lines = ["Keep \\$5 literal and fix \\\\$10 total.\n"]
        violations = rule.check_file(lines)
        assert len(violations) == 1

        fixed = rule.fix_violation(lines.copy(), violations[0])
        assert fixed == ["Keep \\$5 literal and fix \\\\\\$10 total.\n"]
        assert rule.check_file(fixed) == []

    @pytest.mark.parametrize("ending", ["\n", "\r\n", ""])
    def test_fix_preserves_line_endings(
        self, rule: RuleDollarMathCollision, ending: str
    ) -> None:
        """Auto-fix must preserve LF, CRLF, and absent trailing line endings."""
        lines = [f"Total cost: $50 USD{ending}"]
        violations = rule.check_file(lines)
        assert len(violations) == 1

        fixed = rule.fix_violation(lines.copy(), violations[0])
        assert fixed == [f"Total cost: \\$50 USD{ending}"]

    def test_fix_is_idempotent_and_never_double_escapes(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Applying fix_violation twice must produce identical output without double-escaping."""
        lines = ["- Frictionless $1/mo & $10/yr pricing\n"]
        violations = rule.check_file(lines)
        assert len(violations) == 1

        fixed_once = rule.fix_violation(lines.copy(), violations[0])
        fixed_twice = rule.fix_violation(fixed_once.copy(), violations[0])
        assert fixed_twice == fixed_once
        assert rule.check_file(fixed_twice) == []

    def test_fix_ignores_out_of_range_violation_line(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Out-of-range violation line numbers should return lines unchanged."""
        lines = ["Clean line.\n"]
        violations = rule.check_file(["Cost: $10\n"])
        out_of_range = violations[0]
        out_of_range.line_number = 99

        assert rule.fix_violation(lines.copy(), out_of_range) == lines


class TestDigitLeadingInlineMath:
    """Tests for Issue #99: preserving legitimate digit-leading inline LaTeX math spans."""

    @pytest.mark.parametrize(
        "line",
        [
            pytest.param(
                r"Gregorian years ($1583 \le Y \le 4099$) are supported.",
                id="inequality-range",
            ),
            pytest.param(
                r"Retry delay ($500\text{ms} \times 2^{\text{attempt}-1} + \text{jitter}$) runs.",
                id="text-macro-and-exponent",
            ),
            pytest.param(
                r"State space ($2.18 \times 10^{14}$) exceeds cache size.",
                id="scientific-notation",
            ),
            pytest.param(
                r"Output resolution ($1024 \times 1024$) is fixed.",
                id="dimensions-times",
            ),
            pytest.param(
                r"Throughput ($8 \times 24 = 192$ URLs/day) stays under quota.",
                id="multiplication-equation",
            ),
            pytest.param(
                r"Synodic period satisfies $1/S = 1/P_{J} - 1/P_{S}$.",
                id="fraction-equation-with-subscripts",
            ),
            pytest.param(
                r"Fade transition ($100\% \to 0\%$) runs over 300ms.",
                id="percentage-arrow",
            ),
            pytest.param(
                r"Bit weights ($32, 16, 8, 4, 2, 1$) map cleanly.",
                id="numeric-tuple",
            ),
            pytest.param(
                r"Metonic 19-year cycle ($235$ lunar months $= 19$ solar years).",
                id="standalone-number-with-non-digit-math",
            ),
        ],
    )
    def test_issue_99_repro_case_1_single_digit_leading_math_spans(
        self, rule: RuleDollarMathCollision, line: str
    ) -> None:
        """Issue #99 Case 1: single digit-leading inline math spans must produce 0 violations."""
        assert rule.check_file([line]) == []

    @pytest.mark.parametrize(
        "line",
        [
            pytest.param(
                r"| **Statements** | $99.18\%$ | $95.00\%$ | ✓ PASS |",
                id="coverage-table-row",
            ),
            pytest.param(
                r"QR versions ($21 \times 21$ up to $97 \times 97$ modules).",
                id="two-dimension-spans",
            ),
            pytest.param(
                r"Scoring ($3\text{ pts}$ for 5, plus $1\text{ pt}$ for each additional module).",
                id="two-text-unit-spans",
            ),
            pytest.param(
                r"Deviation from $50\%$ ($10\text{ pts}$ per $5\%$ deviation).",
                id="three-percentage-and-unit-spans",
            ),
        ],
    )
    def test_issue_99_repro_case_2_multiple_digit_leading_math_spans(
        self, rule: RuleDollarMathCollision, line: str
    ) -> None:
        """Issue #99 Case 2: multiple digit-leading inline math spans must produce 0 violations."""
        assert rule.check_file([line]) == []

    def test_issue_99_repro_case_3_mixed_non_digit_and_digit_leading_math(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Issue #99 Case 3: non-digit math paired with digit-leading math must pass."""
        line = r"Coverage target ($\ge 95\%$ global baseline, $100\%$ on core)."
        assert rule.check_file([line]) == []

    def test_wrapped_multiline_digit_leading_math_passes(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Digit-leading inline math wrapped across paragraph lines should produce 0 violations."""
        lines = [
            "Consider the sum $1 + 2",
            "= 3$ in this paragraph.",
        ]
        assert rule.check_file(lines) == []

    @pytest.mark.parametrize(
        "line",
        [
            pytest.param("Included bonus (a $30 value) at signup.", id="single-paren-value"),
            pytest.param("Available for under $100 total.", id="single-under-100"),
            pytest.param("Minimum fee is $0.00 today.", id="single-zero-decimal"),
            pytest.param("Plans start at $25+/month.", id="single-plus-month"),
            pytest.param("Options are $35, $50, or $100.", id="multi-currency-list"),
            pytest.param("Pricing is $15–$79+/mo depending on seats.", id="multi-currency-range"),
            pytest.param("Subscription is $1.99/mo ($19/yr).", id="multi-currency-parenthetical"),
            pytest.param("Plans include $1/mo & $10/yr options.", id="multi-currency-ampersand"),
            pytest.param("Prices range from $10 to $20.", id="multi-currency-prose-range"),
        ],
    )
    def test_genuine_single_and_multi_currency_still_detected(
        self, rule: RuleDollarMathCollision, line: str
    ) -> None:
        """Genuine single and multi-currency patterns must continue to be flagged."""
        violations = rule.check_file([line])

        assert len(violations) == 1
        assert violations[0].line_number == 1
        assert violations[0].rule_id == "MD-MATH-001"

    @pytest.mark.parametrize(
        "line",
        [
            pytest.param("Plan costs $10/mo$ in stray delimiters.", id="billing-mo"),
            pytest.param("Plan costs $10/yr$ in stray delimiters.", id="billing-yr"),
            pytest.param("Plan costs $10/month$ in stray delimiters.", id="billing-month"),
            pytest.param("Plan costs $10/year$ in stray delimiters.", id="billing-year"),
            pytest.param("Budget is $10 USD$ total.", id="currency-word-usd"),
            pytest.param("Target is $50k$ this quarter.", id="currency-shorthand-50k"),
            pytest.param("Tier is $10+$ per seat.", id="trailing-operator"),
            pytest.param("Amount is $10,$ before tax.", id="trailing-comma"),
            pytest.param("Value $10)$ has unmatched closing paren.", id="unmatched-closing-paren"),
            pytest.param("Tight ampersand $10&20$ must trigger Pattern A.", id="tight-ampersand"),
        ],
    )
    def test_adversarial_currency_adjacent_pairs_still_detected(
        self, rule: RuleDollarMathCollision, line: str
    ) -> None:
        """Stray '$' pairs wrapping currency suffixes, words, or dangling punctuation must fail."""
        violations = rule.check_file([line])

        assert len(violations) == 1
        assert violations[0].line_number == 1

    def test_mixed_currency_and_non_digit_math_flags_only_currency(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Mixed currency + non-digit math flags only currency and keeps '$\\rightarrow$'."""
        lines = [
            r"**$1.00 / mo:** Payment fee of $0.33 $\rightarrow$ **33.0% loss** (Net: $0.67)."
        ]
        violations = rule.check_file(lines)

        assert len(violations) == 1
        fixed = rule.fix_violation(lines.copy(), violations[0])
        assert fixed == [
            r"**\$1.00 / mo:** Payment fee of \$0.33 $\rightarrow$ **33.0% loss** (Net: \$0.67)."
        ]
        assert rule.check_file(fixed) == []

    def test_mixed_currency_and_digit_leading_math_flags_only_currency(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Mixed currency + digit-leading math flags '$10' and preserves '$1024 \\times 1024$'."""
        lines = [r"Fee is $10 for $1024 \times 1024$ export."]
        violations = rule.check_file(lines)

        assert len(violations) == 1
        fixed = rule.fix_violation(lines.copy(), violations[0])
        assert fixed == [r"Fee is \$10 for $1024 \times 1024$ export."]
        assert rule.check_file(fixed) == []

    @pytest.mark.parametrize(
        ("line", "expected"),
        [
            pytest.param(
                "Cost is $10($x = 1$)",
                r"Cost is \$10($x = 1$)",
                id="currency-abutting-paren-math",
            ),
            pytest.param(
                "Cost is $10/mo($x = 1$)",
                r"Cost is \$10/mo($x = 1$)",
                id="billing-suffix-abutting-paren-math",
            ),
        ],
    )
    def test_currency_abutting_inline_math_without_space_flags_only_currency(
        self, rule: RuleDollarMathCollision, line: str, expected: str
    ) -> None:
        """Currency immediately abutting '($x = 1$)' flags currency without mis-pairing math."""
        violations = rule.check_file([line])

        assert len(violations) == 1
        fixed = rule.fix_violation([line], violations[0])
        assert fixed == [expected]
        assert rule.check_file(fixed) == []

    def test_unbalanced_dollar_alongside_digit_leading_math_flags_only_unbalanced(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Unbalanced '$token' alongside valid digit-leading math flags only '$token'."""
        lines = [r"Scale $1024 \times 1024$ with $token"]
        violations = rule.check_file(lines)

        assert len(violations) == 1
        fixed = rule.fix_violation(lines.copy(), violations[0])
        assert fixed == [r"Scale $1024 \times 1024$ with \$token"]
        assert rule.check_file(fixed) == []

    @pytest.mark.parametrize("flavor", ["katex", "intellij"])
    def test_strict_flavors_preserve_tight_digit_leading_math_and_flag_padded_pairs(
        self, flavor: str
    ) -> None:
        """Strict flavors preserve tight digit-leading math while still flagging space padding."""
        strict_rule = RuleDollarMathCollision(flavor_target=flavor)

        assert strict_rule.check_file([r"Output ($1024 \times 1024$) matches."]) == []
        assert (
            strict_rule.check_file([r"| **Statements** | $99.18\%$ | $95.00\%$ | ✓ PASS |"])
            == []
        )

        padded_non_digit = strict_rule.check_file(["Symbol $ foo $ used with spaces."])
        assert len(padded_non_digit) == 1

        padded_digit = strict_rule.check_file([r"Padded $ 99.18\% $ value."])
        assert len(padded_digit) == 1


class TestDigitLeadingMathAutoFixAndDialects:
    """Phase 2 tests: auto-fix parity, idempotency, dialects, and edge cases."""

    def test_fix_mixed_currency_and_arrow_math_is_idempotent(
        self, rule: RuleDollarMathCollision
    ) -> None:
        """Auto-fix on mixed currency + '$\\rightarrow$' escapes only currency and is idempotent."""
        lines = [
            r"**$1.00 / mo:** Payment fee of $0.33 $\rightarrow$ **33.0% loss** (Net: $0.67)."
            + "\n"
        ]
        expected = [
            r"**\$1.00 / mo:** Payment fee of \$0.33 $\rightarrow$ **33.0% loss** (Net: \$0.67)."
            + "\n"
        ]
        violations = rule.check_file(lines)
        assert len(violations) == 1

        fixed_once = rule.fix_violation(lines.copy(), violations[0])
        assert fixed_once == expected
        assert rule.check_file(fixed_once) == []

        fixed_twice = rule.fix_violation(fixed_once.copy(), violations[0])
        assert fixed_twice == fixed_once

    @pytest.mark.parametrize(
        ("line", "expected"),
        [
            pytest.param(
                r"Fee is $10 for $1024 \times 1024$ export." + "\n",
                r"Fee is \$10 for $1024 \times 1024$ export." + "\n",
                id="mixed-prose-currency-and-digit-math",
            ),
            pytest.param(
                r"| **Plan** | $10/mo | $99.18\%$ | $95.00\%$ |" + "\n",
                r"| **Plan** | \$10/mo | $99.18\%$ | $95.00\%$ |" + "\n",
                id="table-row-currency-and-two-percentages",
            ),
            pytest.param(
                r"| **Scale** | $15–$79+/mo | $1024 \times 1024$ | $\ge 95\%$ |" + "\n",
                r"| **Scale** | \$15–\$79+/mo | $1024 \times 1024$ | $\ge 95\%$ |" + "\n",
                id="table-row-range-and-mixed-math",
            ),
            pytest.param(
                r"| **Bonus** | (a $30 value) | $235$ | $32, 16, 8, 4, 2, 1$ |" + "\n",
                r"| **Bonus** | (a \$30 value) | $235$ | $32, 16, 8, 4, 2, 1$ |" + "\n",
                id="table-row-value-and-numeric-tuples",
            ),
            pytest.param(
                r"Scale $1024 \times 1024$ with $token" + "\n",
                r"Scale $1024 \times 1024$ with \$token" + "\n",
                id="unbalanced-dollar-with-digit-math",
            ),
        ],
    )
    def test_fix_mixed_currency_and_digit_leading_math_preserves_math_and_parity(
        self, rule: RuleDollarMathCollision, line: str, expected: str
    ) -> None:
        """Auto-fix escapes only currency/unbalanced '$' and preserves math spans idempotently."""
        violations = rule.check_file([line])
        assert len(violations) == 1

        fixed_once = rule.fix_violation([line], violations[0])
        assert fixed_once == [expected]
        assert rule.check_file(fixed_once) == []

        fixed_twice = rule.fix_violation(fixed_once.copy(), violations[0])
        assert fixed_twice == fixed_once

    @pytest.mark.parametrize("ending", ["\n", "\r\n", ""])
    @pytest.mark.parametrize(
        ("body", "expected_body"),
        [
            pytest.param(
                "Included bonus (a $30 value) at signup.",
                r"Included bonus (a \$30 value) at signup.",
                id="single-currency",
            ),
            pytest.param(
                "Pricing is $15–$79+/mo depending on seats.",
                r"Pricing is \$15–\$79+/mo depending on seats.",
                id="currency-range",
            ),
            pytest.param(
                "Options are $35, $50, or $100.",
                r"Options are \$35, \$50, or \$100.",
                id="currency-list",
            ),
            pytest.param(
                "Subscription is $1.99/mo ($19/yr).",
                r"Subscription is \$1.99/mo (\$19/yr).",
                id="parenthetical-currency",
            ),
            pytest.param(
                r"Fee is $10 for $1024 \times 1024$ export.",
                r"Fee is \$10 for $1024 \times 1024$ export.",
                id="mixed-currency-digit-math",
            ),
            pytest.param(
                r"**$1.00 / mo:** Fee $0.33 $\rightarrow$ Net: $0.67.",
                r"**\$1.00 / mo:** Fee \$0.33 $\rightarrow$ Net: \$0.67.",
                id="mixed-currency-arrow-math",
            ),
        ],
    )
    def test_fix_idempotency_and_line_ending_preservation(
        self,
        rule: RuleDollarMathCollision,
        body: str,
        expected_body: str,
        ending: str,
    ) -> None:
        """Auto-fix is strictly idempotent and preserves LF, CRLF, and absent trailing newlines."""
        lines = [f"{body}{ending}"]
        violations = rule.check_file(lines)
        assert len(violations) == 1

        fixed_once = rule.fix_violation(lines.copy(), violations[0])
        assert fixed_once == [f"{expected_body}{ending}"]
        assert rule.check_file(fixed_once) == []

        fixed_twice = rule.fix_violation(fixed_once.copy(), violations[0])
        assert fixed_twice == fixed_once

    def test_currency_detection_disabled_preserves_digit_math_and_fixes_unbalanced(
        self,
    ) -> None:
        """With currency_detection=False, digit-leading math passes and stray '$' is fixed."""
        no_currency_rule = RuleDollarMathCollision(currency_detection=False)

        assert no_currency_rule.check_file([r"Metonic cycle ($235$ lunar months)."]) == []
        assert (
            no_currency_rule.check_file(
                [r"| **Statements** | $99.18\%$ | $95.00\%$ | ✓ PASS |"]
            )
            == []
        )

        lines = [r"Scale $1024 \times 1024$ with $token" + "\n"]
        violations = no_currency_rule.check_file(lines)
        assert len(violations) == 1
        fixed = no_currency_rule.fix_violation(lines.copy(), violations[0])
        assert fixed == [r"Scale $1024 \times 1024$ with \$token" + "\n"]
        assert no_currency_rule.check_file(fixed) == []

    @pytest.mark.parametrize("flavor", ["commonmark", "github", "katex", "intellij"])
    def test_flavor_targets_with_digit_leading_math_and_padded_pairs(
        self, flavor: str
    ) -> None:
        """All flavor targets preserve tight digit-leading math; strict flavors fix padded pairs."""
        flavor_rule = RuleDollarMathCollision(flavor_target=flavor)

        assert flavor_rule.check_file([r"Value ($235$) and ($99.18\%$) stay valid."]) == []

        padded_lines = [r"Padded $ 99.18\% $ value." + "\n"]
        padded_violations = flavor_rule.check_file(padded_lines)
        if flavor in {"katex", "intellij"}:
            assert len(padded_violations) == 1
            fixed = flavor_rule.fix_violation(padded_lines.copy(), padded_violations[0])
            assert fixed == [r"Padded \$ 99.18\% \$ value." + "\n"]
            assert flavor_rule.check_file(fixed) == []
            assert flavor_rule.fix_violation(fixed.copy(), padded_violations[0]) == fixed
        else:
            assert padded_violations == []



