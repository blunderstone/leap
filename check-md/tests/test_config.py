"""
test_config.py — Tests for configuration file support.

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

import tempfile
from pathlib import Path

import pytest

from check_md.config import RULE_KEY_MAP, CheckMdConfig, RuleConfig, ScoringConfig


class TestCheckMdConfig:
    """Tests for CheckMdConfig loading and parsing."""

    def test_load_empty_config(self) -> None:
        """Should handle empty config file."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yml", delete=False) as f:
            f.write("")
            temp_path = Path(f.name)

        try:
            config = CheckMdConfig.load(temp_path)
            assert config.rules == {}
            assert config.scoring.minimum_project_score == 80
            assert config.exclude == []
        finally:
            temp_path.unlink()

    def test_load_rules_config(self) -> None:
        """Should parse rules configuration."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yml", delete=False) as f:
            f.write(
                """
rules:
  rule_1:
    enabled: true
    severity: error
  rule_2:
    enabled: false
    severity: warning
  rule_4:
    enabled: true
    severity: info
"""
            )
            temp_path = Path(f.name)

        try:
            config = CheckMdConfig.load(temp_path)
            assert config.rules["rule_1"].enabled is True
            assert config.rules["rule_1"].severity == "error"
            assert config.rules["rule_2"].enabled is False
            assert config.rules["rule_2"].severity == "warning"
            assert config.rules["rule_4"].enabled is True
            assert config.rules["rule_4"].severity == "info"
        finally:
            temp_path.unlink()

    def test_load_simple_boolean_rules(self) -> None:
        """Should parse simple boolean rule config."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yml", delete=False) as f:
            f.write(
                """
rules:
  rule_1: true
  rule_2: false
"""
            )
            temp_path = Path(f.name)

        try:
            config = CheckMdConfig.load(temp_path)
            assert config.rules["rule_1"].enabled is True
            assert config.rules["rule_2"].enabled is False
        finally:
            temp_path.unlink()

    def test_load_scoring_config(self) -> None:
        """Should parse scoring configuration."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yml", delete=False) as f:
            f.write(
                """
scoring:
  minimum_project_score: 85
  minimum_module_score: 75
"""
            )
            temp_path = Path(f.name)

        try:
            config = CheckMdConfig.load(temp_path)
            assert config.scoring.minimum_project_score == 85
            assert config.scoring.minimum_module_score == 75
        finally:
            temp_path.unlink()

    def test_load_exclude_patterns(self) -> None:
        """Should parse exclusion patterns."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yml", delete=False) as f:
            f.write(
                """
exclude:
  - "node_modules/**"
  - "build/**"
  - "*.generated.md"
"""
            )
            temp_path = Path(f.name)

        try:
            config = CheckMdConfig.load(temp_path)
            assert config.exclude == ["node_modules/**", "build/**", "*.generated.md"]
        finally:
            temp_path.unlink()

    def test_load_complete_config(self) -> None:
        """Should parse complete configuration file."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yml", delete=False) as f:
            f.write(
                """
rules:
  rule_1:
    enabled: true
    severity: error
  rule_2:
    enabled: true
    severity: error
  rule_4:
    enabled: false
    severity: warning

scoring:
  minimum_project_score: 90
  minimum_module_score: 85

exclude:
  - "node_modules/**"
  - "build/**"
"""
            )
            temp_path = Path(f.name)

        try:
            config = CheckMdConfig.load(temp_path)
            assert len(config.rules) == 3
            assert config.rules["rule_4"].enabled is False
            assert config.scoring.minimum_project_score == 90
            assert len(config.exclude) == 2
        finally:
            temp_path.unlink()

    def test_is_rule_enabled_default(self) -> None:
        """Should return True for unconfigured rules."""
        config = CheckMdConfig()
        assert config.is_rule_enabled("ADR-002-R1") is True
        assert config.is_rule_enabled("ADR-002-R2") is True
        assert config.is_rule_enabled("ADR-002-R4") is True

    def test_is_rule_enabled_configured(self) -> None:
        """Should respect configured rule state."""
        config = CheckMdConfig(
            rules={
                "rule_1": RuleConfig(enabled=True),
                "rule_2": RuleConfig(enabled=False),
            }
        )
        assert config.is_rule_enabled("ADR-002-R1") is True
        assert config.is_rule_enabled("ADR-002-R2") is False
        assert config.is_rule_enabled("ADR-002-R4") is True  # default

    def test_get_rule_severity_default(self) -> None:
        """Should return 'error' for unconfigured rules."""
        config = CheckMdConfig()
        assert config.get_rule_severity("ADR-002-R1") == "error"
        assert config.get_rule_severity("ADR-002-R2") == "error"

    def test_get_rule_severity_configured(self) -> None:
        """Should return configured severity."""
        config = CheckMdConfig(
            rules={
                "rule_1": RuleConfig(enabled=True, severity="warning"),
                "rule_2": RuleConfig(enabled=True, severity="info"),
            }
        )
        assert config.get_rule_severity("ADR-002-R1") == "warning"
        assert config.get_rule_severity("ADR-002-R2") == "info"
        assert config.get_rule_severity("ADR-002-R4") == "error"  # default

    def test_find_config_in_current_directory(self) -> None:
        """Should find config in current directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_path = Path(tmpdir).resolve()
            config_path = temp_path / ".check-md.yml"
            config_path.write_text("rules: {}")

            found = CheckMdConfig.find_config(temp_path)
            assert found is not None
            assert found.resolve() == config_path.resolve()

    def test_find_config_in_parent_directory(self) -> None:
        """Should find config in parent directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_path = Path(tmpdir).resolve()
            config_path = temp_path / ".check-md.yml"
            config_path.write_text("rules: {}")

            # Search from subdirectory
            subdir = temp_path / "subdir"
            subdir.mkdir()

            found = CheckMdConfig.find_config(subdir)
            assert found is not None
            assert found.resolve() == config_path.resolve()

    def test_find_config_not_found(self) -> None:
        """Should return None if config not found."""
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_path = Path(tmpdir)
            found = CheckMdConfig.find_config(temp_path)
            assert found is None

    def test_load_raises_on_missing_file(self) -> None:
        """Should raise FileNotFoundError for missing config."""
        with pytest.raises(FileNotFoundError):
            CheckMdConfig.load(Path("/nonexistent/.check-md.yml"))

    def test_load_exclude_non_list_value(self) -> None:
        """Should handle non-list exclude value gracefully."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yml", delete=False) as f:
            f.write(
                """
exclude: "single_string_not_list"
"""
            )
            temp_path = Path(f.name)

        try:
            config = CheckMdConfig.load(temp_path)
            # Should default to empty list when exclude is not a list
            assert config.exclude == []
        finally:
            temp_path.unlink()

    def test_is_rule_enabled_all_five_rules_short_keys(self) -> None:
        """Should resolve rule_1 through rule_5 for all five ADR-002 rule IDs."""
        config = CheckMdConfig(
            rules={
                "rule_1": RuleConfig(enabled=False),
                "rule_2": RuleConfig(enabled=True),
                "rule_3": RuleConfig(enabled=False),
                "rule_4": RuleConfig(enabled=True),
                "rule_5": RuleConfig(enabled=False),
            }
        )
        assert config.is_rule_enabled("ADR-002-R1") is False, "ADR-002-R1 should map to rule_1"
        assert config.is_rule_enabled("ADR-002-R2") is True, "ADR-002-R2 should map to rule_2"
        assert config.is_rule_enabled("ADR-002-R3") is False, "ADR-002-R3 should map to rule_3"
        assert config.is_rule_enabled("ADR-002-R4") is True, "ADR-002-R4 should map to rule_4"
        assert config.is_rule_enabled("ADR-002-R5") is False, "ADR-002-R5 should map to rule_5"

    def test_get_rule_severity_all_five_rules_short_keys(self) -> None:
        """Should return configured severity for all five ADR-002 rules via short keys."""
        config = CheckMdConfig(
            rules={
                "rule_1": RuleConfig(severity="error"),
                "rule_2": RuleConfig(severity="warning"),
                "rule_3": RuleConfig(severity="info"),
                "rule_4": RuleConfig(severity="warning"),
                "rule_5": RuleConfig(severity="info"),
            }
        )
        assert config.get_rule_severity("ADR-002-R1") == "error"
        assert config.get_rule_severity("ADR-002-R2") == "warning"
        assert config.get_rule_severity("ADR-002-R3") == "info"
        assert config.get_rule_severity("ADR-002-R4") == "warning"
        assert config.get_rule_severity("ADR-002-R5") == "info"

    def test_configure_rules_by_full_rule_id(self, tmp_path: Path) -> None:
        """Should support configuring rules using full ADR-002-R* identifiers."""
        config_path = tmp_path / ".check-md.yml"
        config_path.write_text(
            """
rules:
  ADR-002-R2:
    enabled: false
    severity: warning
  ADR-002-R3: false
  ADR-002-R5:
    enabled: true
    severity: info
""",
            encoding="utf-8",
        )

        config = CheckMdConfig.load(config_path)

        assert config.is_rule_enabled("ADR-002-R2") is False
        assert config.get_rule_severity("ADR-002-R2") == "warning"
        assert config.is_rule_enabled("ADR-002-R3") is False
        assert config.is_rule_enabled("ADR-002-R5") is True
        assert config.get_rule_severity("ADR-002-R5") == "info"
        assert config.is_rule_enabled("ADR-002-R1") is True
        assert config.get_rule_severity("ADR-002-R1") == "error"

    def test_load_empty_yaml_sections(self, tmp_path: Path) -> None:
        """Should handle null/empty rules, scoring, and exclude sections without crashing."""
        config_path = tmp_path / ".check-md.yml"
        config_path.write_text(
            """
rules:
scoring:
exclude:
""",
            encoding="utf-8",
        )

        config = CheckMdConfig.load(config_path)

        assert config.rules == {}
        assert config.scoring.minimum_project_score == 80.0
        assert config.scoring.minimum_module_score is None
        assert config.exclude == []

    def test_load_case_insensitive_severities(self, tmp_path: Path) -> None:
        """Should normalize configured severities case-insensitively."""
        config_path = tmp_path / ".check-md.yml"
        config_path.write_text(
            """
rules:
  rule_1:
    severity: ERROR
  rule_2:
    severity: WARNING
  rule_3:
    severity: Info
""",
            encoding="utf-8",
        )

        config = CheckMdConfig.load(config_path)

        assert config.get_rule_severity("ADR-002-R1") == "error"
        assert config.get_rule_severity("ADR-002-R2") == "warning"
        assert config.get_rule_severity("ADR-002-R3") == "info"

    def test_load_invalid_severity_warns_and_falls_back_to_error(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Should warn on stderr and fall back to 'error' without discarding other settings."""
        config_path = tmp_path / ".check-md.yml"
        config_path.write_text(
            """
rules:
  rule_2:
    enabled: false
    severity: critical
  rule_3:
    enabled: true
    severity: warning
scoring:
  minimum_project_score: 92.5
exclude:
  - "build/**"
""",
            encoding="utf-8",
        )

        config = CheckMdConfig.load(config_path)
        captured = capsys.readouterr()

        assert (
            "critical" in captured.err
        ), "stderr warning should mention the invalid severity value"
        assert "rule_2" in captured.err, "stderr warning should mention the affected rule key"
        assert config.get_rule_severity("ADR-002-R2") == "error"
        assert config.is_rule_enabled("ADR-002-R2") is False, "sibling enabled flag must be kept"
        assert config.get_rule_severity("ADR-002-R3") == "warning", "other rules must be kept"
        assert config.scoring.minimum_project_score == 92.5, "scoring section must be kept"
        assert config.exclude == ["build/**"], "exclude section must be kept"

    def test_load_float_scoring_thresholds(self, tmp_path: Path) -> None:
        """Should preserve floating-point scoring thresholds and default to float 80.0."""
        default_scoring = ScoringConfig()
        assert default_scoring.minimum_project_score == 80.0
        assert isinstance(default_scoring.minimum_project_score, float)
        assert default_scoring.minimum_module_score is None

        config_path = tmp_path / ".check-md.yml"
        config_path.write_text(
            """
scoring:
  minimum_project_score: 85.5
  minimum_module_score: 72.25
""",
            encoding="utf-8",
        )

        config = CheckMdConfig.load(config_path)

        assert config.scoring.minimum_project_score == 85.5
        assert isinstance(config.scoring.minimum_project_score, float)
        assert config.scoring.minimum_module_score == 72.25
        assert isinstance(config.scoring.minimum_module_score, float)

    def test_math_rule_default_severity_is_warning_while_adr002_remains_error(self) -> None:
        """MD-MATH-001 should default to 'warning' while ADR-002 rules keep 'error'."""
        config = CheckMdConfig()

        assert config.is_rule_enabled("MD-MATH-001") is True
        assert config.get_rule_severity("MD-MATH-001") == "warning"
        assert config.get_rule_options("MD-MATH-001") == {}
        for idx in range(1, 6):
            assert config.get_rule_severity(f"ADR-002-R{idx}") == "error"

    def test_math_rule_config_via_alias_and_canonical_id(self, tmp_path: Path) -> None:
        """Should resolve MD-MATH-001 via alias or canonical ID, including options."""
        alias_cfg_path = tmp_path / "alias.yml"
        alias_cfg_path.write_text(
            """
rules:
  no-unescaped-dollar-math-collision:
    enabled: true
    severity: error
    currency_detection: false
    flavor_target: KaTeX
""",
            encoding="utf-8",
        )
        alias_cfg = CheckMdConfig.load(alias_cfg_path)
        assert alias_cfg.is_rule_enabled("MD-MATH-001") is True
        assert alias_cfg.get_rule_severity("MD-MATH-001") == "error"
        assert alias_cfg.get_rule_options("MD-MATH-001") == {
            "currency_detection": False,
            "flavor_target": "katex",
        }

        id_cfg_path = tmp_path / "id.yml"
        id_cfg_path.write_text(
            """
rules:
  MD-MATH-001:
    enabled: false
    severity: info
    currency_detection: true
    flavor_target: commonmark
""",
            encoding="utf-8",
        )
        id_cfg = CheckMdConfig.load(id_cfg_path)
        assert id_cfg.is_rule_enabled("MD-MATH-001") is False
        assert id_cfg.get_rule_severity("MD-MATH-001") == "info"
        assert id_cfg.get_rule_options("MD-MATH-001") == {
            "currency_detection": True,
            "flavor_target": "commonmark",
        }

    def test_math_rule_boolean_shorthand_and_omitted_severity(
        self, tmp_path: Path
    ) -> None:
        """Boolean false disables MD-MATH-001; omitting severity keeps 'warning' default."""
        bool_path = tmp_path / "bool.yml"
        bool_path.write_text(
            "rules:\n  no-unescaped-dollar-math-collision: false\n",
            encoding="utf-8",
        )
        bool_cfg = CheckMdConfig.load(bool_path)
        assert bool_cfg.is_rule_enabled("MD-MATH-001") is False
        assert bool_cfg.get_rule_severity("MD-MATH-001") == "warning"

        opts_path = tmp_path / "opts.yml"
        opts_path.write_text(
            "rules:\n  no-unescaped-dollar-math-collision:\n    currency_detection: false\n",
            encoding="utf-8",
        )
        opts_cfg = CheckMdConfig.load(opts_path)
        assert opts_cfg.is_rule_enabled("MD-MATH-001") is True
        assert opts_cfg.get_rule_severity("MD-MATH-001") == "warning"
        assert opts_cfg.get_rule_options("MD-MATH-001") == {"currency_detection": False}

    def test_math_rule_invalid_flavor_and_severity_warn_and_fallback(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Invalid flavor_target and severity should warn on stderr and fall back cleanly."""
        cfg_path = tmp_path / ".check-md.yml"
        cfg_path.write_text(
            """
rules:
  no-unescaped-dollar-math-collision:
    enabled: true
    severity: bogus
    flavor_target: latex-invalid
""",
            encoding="utf-8",
        )
        config = CheckMdConfig.load(cfg_path)
        captured = capsys.readouterr()

        assert "bogus" in captured.err
        assert "latex-invalid" in captured.err
        assert config.get_rule_severity("MD-MATH-001") == "warning"
        assert config.get_rule_options("MD-MATH-001")["flavor_target"] == "github"

    def test_date_rule_key_map_and_default_error_severity(self) -> None:
        """MD-DATE-001 should map to iso-date-format and default to enabled ERROR."""
        assert RULE_KEY_MAP.get("MD-DATE-001") == "iso-date-format"

        config = CheckMdConfig()
        assert config.is_rule_enabled("MD-DATE-001") is True
        assert config.get_rule_severity("MD-DATE-001") == "error"

    def test_date_rule_config_via_slug_and_canonical_id(self, tmp_path: Path) -> None:
        """Should resolve MD-DATE-001 via iso-date-format slug or canonical ID."""
        slug_cfg_path = tmp_path / "slug.yml"
        slug_cfg_path.write_text(
            "rules:\n  iso-date-format:\n    enabled: true\n    severity: warning\n",
            encoding="utf-8",
        )
        slug_cfg = CheckMdConfig.load(slug_cfg_path)
        assert slug_cfg.is_rule_enabled("MD-DATE-001") is True
        assert slug_cfg.get_rule_severity("MD-DATE-001") == "warning"

        id_cfg_path = tmp_path / "id.yml"
        id_cfg_path.write_text(
            "rules:\n  MD-DATE-001:\n    enabled: false\n    severity: info\n",
            encoding="utf-8",
        )
        id_cfg = CheckMdConfig.load(id_cfg_path)
        assert id_cfg.is_rule_enabled("MD-DATE-001") is False
        assert id_cfg.get_rule_severity("MD-DATE-001") == "info"

    def test_date_rule_boolean_shorthand_and_invalid_severity_fallback(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Boolean false disables MD-DATE-001; invalid severity falls back to 'error'."""
        bool_path = tmp_path / "bool.yml"
        bool_path.write_text("rules:\n  iso-date-format: false\n", encoding="utf-8")
        bool_cfg = CheckMdConfig.load(bool_path)
        assert bool_cfg.is_rule_enabled("MD-DATE-001") is False
        assert bool_cfg.get_rule_severity("MD-DATE-001") == "error"

        bad_path = tmp_path / "bad.yml"
        bad_path.write_text(
            "rules:\n  iso-date-format:\n    severity: critical\n",
            encoding="utf-8",
        )
        bad_cfg = CheckMdConfig.load(bad_path)
        captured = capsys.readouterr()
        assert "critical" in captured.err
        assert bad_cfg.get_rule_severity("MD-DATE-001") == "error"

