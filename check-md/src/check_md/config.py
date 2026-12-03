"""
config.py — Configuration file support for check-md.

This module handles loading and parsing .check-md.yml configuration files.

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

import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

# Mapping from canonical rule IDs to short/alias .check-md.yml keys
RULE_KEY_MAP: dict[str, str] = {
    "ADR-002-R1": "rule_1",
    "ADR-002-R2": "rule_2",
    "ADR-002-R3": "rule_3",
    "ADR-002-R4": "rule_4",
    "ADR-002-R5": "rule_5",
    "MD-MATH-001": "no-unescaped-dollar-math-collision",
}

DEFAULT_SEVERITY = "error"
RULE_DEFAULT_SEVERITIES: dict[str, str] = {
    "MD-MATH-001": "warning",
    "no-unescaped-dollar-math-collision": "warning",
}
VALID_SEVERITIES = frozenset({DEFAULT_SEVERITY, "warning", "info"})
DEFAULT_MATH_FLAVOR = "github"
VALID_FLAVOR_TARGETS = frozenset({"commonmark", DEFAULT_MATH_FLAVOR, "katex", "intellij"})
DEFAULT_MINIMUM_PROJECT_SCORE = 80.0


def _normalize_severity(
    raw_severity: object, rule_key: str, default: str = DEFAULT_SEVERITY
) -> str:
    """Normalize and validate a configured severity value.

    Args:
        raw_severity: Raw severity value from YAML configuration
        rule_key: Config key for the rule (used in warning messages)
        default: Fallback severity if value is invalid

    Returns:
        Normalized lowercase severity ("error", "warning", or "info")
    """
    if isinstance(raw_severity, str):
        normalized = raw_severity.strip().lower()
        if normalized in VALID_SEVERITIES:
            return normalized

    print(
        f"Warning: Invalid severity {raw_severity!r} for rule '{rule_key}' "
        f"in .check-md.yml; falling back to '{default}'.",
        file=sys.stderr,
    )
    return default


def _normalize_flavor_target(raw_flavor: object, rule_key: str) -> str:
    """Normalize and validate a configured flavor_target option.

    Args:
        raw_flavor: Raw flavor_target value from YAML configuration
        rule_key: Config key for the rule (used in warning messages)

    Returns:
        Normalized lowercase flavor ("commonmark", "github", "katex", or "intellij")
    """
    if isinstance(raw_flavor, str):
        normalized = raw_flavor.strip().lower()
        if normalized in VALID_FLAVOR_TARGETS:
            return normalized

    print(
        f"Warning: Invalid flavor_target {raw_flavor!r} for rule '{rule_key}' "
        f"in .check-md.yml; falling back to '{DEFAULT_MATH_FLAVOR}'.",
        file=sys.stderr,
    )
    return DEFAULT_MATH_FLAVOR


@dataclass
class RuleConfig:
    """Configuration for a single rule.

    Attributes:
        enabled: Whether the rule is enabled
        severity: Explicit severity override (error, warning, info) or None for rule default
        options: Rule-specific configuration options (e.g., currency_detection, flavor_target)
    """

    enabled: bool = True
    severity: str | None = None
    options: dict[str, Any] = field(default_factory=dict)


@dataclass
class ScoringConfig:
    """Configuration for compliance scoring.

    Attributes:
        minimum_project_score: Minimum acceptable project score (0-100)
        minimum_module_score: Minimum acceptable module score (0-100)
    """

    minimum_project_score: float = DEFAULT_MINIMUM_PROJECT_SCORE
    minimum_module_score: float | None = None


@dataclass
class CheckMdConfig:
    """Complete configuration for check-md.

    Attributes:
        rules: Configuration for each rule (by rule_id)
        scoring: Scoring thresholds
        exclude: List of glob patterns to exclude from checking
    """

    rules: dict[str, RuleConfig] = field(default_factory=dict)
    scoring: ScoringConfig = field(default_factory=ScoringConfig)
    exclude: list[str] = field(default_factory=list)

    @classmethod
    def load(cls, config_path: Path) -> "CheckMdConfig":
        """Load configuration from YAML file.

        Args:
            config_path: Path to .check-md.yml file

        Returns:
            Parsed configuration object

        Raises:
            FileNotFoundError: If config file doesn't exist
            yaml.YAMLError: If config file is malformed
        """
        with open(config_path, encoding="utf-8") as f:
            data = yaml.safe_load(f)

        if data is None:
            data = {}

        # Parse rules
        rules: dict[str, RuleConfig] = {}
        rules_data = data.get("rules")
        if isinstance(rules_data, dict):
            for rule_id, rule_data in rules_data.items():
                rule_key = str(rule_id)
                if isinstance(rule_data, dict):
                    rule_default = RULE_DEFAULT_SEVERITIES.get(rule_key, DEFAULT_SEVERITY)
                    severity: str | None = None
                    if "severity" in rule_data:
                        severity = _normalize_severity(
                            rule_data["severity"], rule_key, default=rule_default
                        )
                    options: dict[str, Any] = {}
                    for opt_key, opt_val in rule_data.items():
                        if opt_key in ("enabled", "severity"):
                            continue
                        if opt_key == "currency_detection":
                            options[opt_key] = bool(opt_val)
                        elif opt_key == "flavor_target":
                            options[opt_key] = _normalize_flavor_target(opt_val, rule_key)
                        else:
                            options[opt_key] = opt_val
                    rules[rule_id] = RuleConfig(
                        enabled=bool(rule_data.get("enabled", True)),
                        severity=severity,
                        options=options,
                    )
                else:
                    # Simple boolean: rules: { rule_1: true }
                    rules[rule_id] = RuleConfig(enabled=bool(rule_data))

        # Parse scoring
        scoring = ScoringConfig()
        scoring_data = data.get("scoring")
        if isinstance(scoring_data, dict):
            raw_project = scoring_data.get("minimum_project_score", DEFAULT_MINIMUM_PROJECT_SCORE)
            raw_module = scoring_data.get("minimum_module_score")
            scoring = ScoringConfig(
                minimum_project_score=(
                    float(raw_project)
                    if raw_project is not None
                    else DEFAULT_MINIMUM_PROJECT_SCORE
                ),
                minimum_module_score=float(raw_module) if raw_module is not None else None,
            )

        # Parse exclude patterns
        exclude = data.get("exclude", [])
        if not isinstance(exclude, list):
            exclude = []

        return cls(rules=rules, scoring=scoring, exclude=exclude)

    @classmethod
    def find_config(cls, start_path: Path) -> Path | None:
        """Find .check-md.yml in current directory or parent directories.

        Searches upward from start_path until a .check-md.yml file is found
        or the filesystem root is reached.

        Args:
            start_path: Directory to start search from

        Returns:
            Path to config file, or None if not found
        """
        current = start_path.resolve()

        # Search upward through parent directories
        while True:
            config_path = current / ".check-md.yml"
            if config_path.exists():
                return config_path

            # Check if we've reached the root
            parent = current.parent
            if parent == current:
                return None

            current = parent

    def _resolve_rule_config(self, rule_id: str) -> RuleConfig | None:
        """Resolve RuleConfig by mapped short key or full rule ID.

        Args:
            rule_id: Rule identifier (e.g., "ADR-002-R1" or "rule_1")

        Returns:
            Matching RuleConfig if configured, or None
        """
        short_key = RULE_KEY_MAP.get(rule_id)
        if short_key is not None and short_key in self.rules:
            return self.rules[short_key]

        if rule_id in self.rules:
            return self.rules[rule_id]

        return None

    def is_rule_enabled(self, rule_id: str) -> bool:
        """Check if a rule is enabled.

        Args:
            rule_id: Rule identifier (e.g., "ADR-002-R1")

        Returns:
            True if rule is enabled (default: True if not configured)
        """
        rule_config = self._resolve_rule_config(rule_id)
        if rule_config is not None:
            return rule_config.enabled

        # Default: enabled
        return True

    def get_rule_severity(self, rule_id: str, default: str | None = None) -> str:
        """Get severity level for a rule.

        Args:
            rule_id: Rule identifier (e.g., "ADR-002-R1", "MD-MATH-001")
            default: Optional per-rule default severity when not explicitly configured

        Returns:
            Severity level: "error", "warning", or "info"
        """
        rule_config = self._resolve_rule_config(rule_id)
        if rule_config is not None and rule_config.severity is not None:
            return rule_config.severity

        if default is not None:
            return default

        return RULE_DEFAULT_SEVERITIES.get(rule_id, DEFAULT_SEVERITY)

    def get_rule_options(self, rule_id: str) -> dict[str, Any]:
        """Get rule-specific configuration options.

        Args:
            rule_id: Rule identifier (e.g., "MD-MATH-001")

        Returns:
            Copy of rule-specific options dictionary (empty if none configured)
        """
        rule_config = self._resolve_rule_config(rule_id)
        if rule_config is not None:
            return dict(rule_config.options)

        return {}
