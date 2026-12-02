#!/usr/bin/env python3
"""
test_install_skills.py — Unit tests for install-skills.py script.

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

import io
import os
import sys
import shutil
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

# Adjust path to import install-skills module
SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(SCRIPTS_DIR))

# Import target functions and configs from install-skills
import importlib
install_skills_mod = importlib.import_module("install-skills")


class TestInstallSkills(unittest.TestCase):

    def setUp(self):
        self.temp_dir = TemporaryDirectory()
        self.project_root = Path(self.temp_dir.name)
        self.skills_dir = self.project_root / ".skills"
        self.skills_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_get_skill_name_with_yaml(self):
        """Should parse name from YAML frontmatter correctly."""
        skill_dir = self.skills_dir / "test-skill-frontmatter"
        skill_dir.mkdir(parents=True, exist_ok=True)
        
        skill_md = skill_dir / "SKILL.md"
        skill_md.write_text(
            "---\n"
            "name: parsed-skill-name\n"
            "version: 1.0.0\n"
            "---\n\n"
            "# Test Skill",
            encoding="utf-8"
        )
        
        name = install_skills_mod.get_skill_name(skill_dir)
        self.assertEqual(name, "parsed-skill-name")

    def test_get_skill_name_with_quoted_yaml(self):
        """Should strip quotes from YAML name if present."""
        skill_dir = self.skills_dir / "test-skill-quoted"
        skill_dir.mkdir(parents=True, exist_ok=True)
        
        skill_md = skill_dir / "SKILL.md"
        skill_md.write_text(
            "---\n"
            "name: \"quoted-skill-name\"\n"
            "---\n",
            encoding="utf-8"
        )
        
        name = install_skills_mod.get_skill_name(skill_dir)
        self.assertEqual(name, "quoted-skill-name")

    def test_get_skill_name_fallback(self):
        """Should fall back to directory name if YAML frontmatter is absent."""
        skill_dir = self.skills_dir / "my-fallback-skill"
        skill_dir.mkdir(parents=True, exist_ok=True)
        
        skill_md = skill_dir / "SKILL.md"
        skill_md.write_text("# Bare Skill with No Frontmatter", encoding="utf-8")
        
        name = install_skills_mod.get_skill_name(skill_dir)
        self.assertEqual(name, "my-fallback-skill")

    def test_install_skills_symlink(self):
        """Should create relative symlinks for all target agents."""
        # Create a test skill
        skill_dir = self.skills_dir / "leap-test"
        skill_dir.mkdir(parents=True, exist_ok=True)
        skill_md = skill_dir / "SKILL.md"
        skill_md.write_text("---\nname: leap-test\n---\n# Content", encoding="utf-8")

        # Run installation
        buf = io.StringIO()
        with redirect_stdout(buf):
            install_skills_mod.install_skills(
                target_agent="all",
                use_symlinks=True,
                repo_root=self.project_root,
                skills_dir=self.skills_dir
            )
        output = buf.getvalue()

        # Check projections for each agent
        agent_configs = {
            "gemini": self.project_root / ".gemini" / "skills" / "leap-test" / "SKILL.md",
            "agy": self.project_root / ".agents" / "skills" / "leap-test" / "SKILL.md",
            "cursor": self.project_root / ".cursor" / "rules" / "leap-test.mdc",
            "windsurf": self.project_root / ".windsurf" / "rules" / "leap-test.md",
            "claude": self.project_root / ".claude" / "commands" / "leap-test.md",
            "aider": self.project_root / ".aider" / "prompts" / "leap-test.md"
        }

        for agent, target_file in agent_configs.items():
            self.assertTrue(target_file.is_symlink(), f"Target {target_file} for '{agent}' should be a symlink")
            
            # Verify relative symlink resolves correctly
            resolved_path = Path(os.readlink(target_file))
            self.assertFalse(resolved_path.is_absolute(), f"Symlink target {resolved_path} should be relative")
            
            full_resolved = (target_file.parent / resolved_path).resolve()
            self.assertEqual(full_resolved, skill_md.resolve())

        self.assertIn(
            "Done: successfully installed 6 skill projections.",
            output,
            "Installing 'all' for 1 skill should produce exactly 6 projections without duplicating aliases"
        )

    def test_install_skills_copy(self):
        """Should copy file contents directly when use_symlinks is False."""
        # Create a test skill
        skill_dir = self.skills_dir / "leap-test"
        skill_dir.mkdir(parents=True, exist_ok=True)
        skill_md = skill_dir / "SKILL.md"
        skill_md.write_text("---\nname: leap-test\n---\n# Content", encoding="utf-8")

        # Run installation in copy mode
        buf = io.StringIO()
        with redirect_stdout(buf):
            install_skills_mod.install_skills(
                target_agent="all",
                use_symlinks=False,
                repo_root=self.project_root,
                skills_dir=self.skills_dir
            )
        output = buf.getvalue()

        # Check physical file projections
        agent_configs = {
            "gemini": self.project_root / ".gemini" / "skills" / "leap-test" / "SKILL.md",
            "agy": self.project_root / ".agents" / "skills" / "leap-test" / "SKILL.md",
            "cursor": self.project_root / ".cursor" / "rules" / "leap-test.mdc",
            "windsurf": self.project_root / ".windsurf" / "rules" / "leap-test.md",
            "claude": self.project_root / ".claude" / "commands" / "leap-test.md",
            "aider": self.project_root / ".aider" / "prompts" / "leap-test.md"
        }

        for agent, target_file in agent_configs.items():
            self.assertTrue(target_file.exists(), f"Copied target {target_file} for '{agent}' should exist")
            self.assertFalse(target_file.is_symlink(), f"Copied target {target_file} for '{agent}' should not be a symlink")
            self.assertEqual(target_file.read_text(encoding="utf-8"), skill_md.read_text(encoding="utf-8"))

        self.assertIn(
            "Done: successfully installed 6 skill projections.",
            output,
            "Copying 'all' for 1 skill should produce exactly 6 projections without duplicating aliases"
        )

    def test_install_selective_agent(self):
        """Should install only for the requested selective agent."""
        # Create a test skill
        skill_dir = self.skills_dir / "leap-test"
        skill_dir.mkdir(parents=True, exist_ok=True)
        skill_md = skill_dir / "SKILL.md"
        skill_md.write_text("---\nname: leap-test\n---\n# Content", encoding="utf-8")

        # Install for gemini only
        install_skills_mod.install_skills(
            target_agent="gemini", 
            use_symlinks=True, 
            repo_root=self.project_root, 
            skills_dir=self.skills_dir
        )

        # Gemini should exist
        gemini_target = self.project_root / ".gemini" / "skills" / "leap-test" / "SKILL.md"
        self.assertTrue(gemini_target.is_symlink())

        # Cursor should NOT exist
        cursor_target = self.project_root / ".cursor" / "rules" / "leap-test.mdc"
        self.assertFalse(cursor_target.exists())

    def test_install_comma_separated_agents(self):
        """Should install for multiple comma-separated agents specifically."""
        # Create a test skill
        skill_dir = self.skills_dir / "leap-test"
        skill_dir.mkdir(parents=True, exist_ok=True)
        skill_md = skill_dir / "SKILL.md"
        skill_md.write_text("---\nname: leap-test\n---\n# Content", encoding="utf-8")

        # Install for gemini and cursor only, with spacing
        install_skills_mod.install_skills(
            target_agent="gemini, cursor", 
            use_symlinks=True, 
            repo_root=self.project_root, 
            skills_dir=self.skills_dir
        )

        # Gemini should exist
        gemini_target = self.project_root / ".gemini" / "skills" / "leap-test" / "SKILL.md"
        self.assertTrue(gemini_target.is_symlink())

        # Cursor should exist
        cursor_target = self.project_root / ".cursor" / "rules" / "leap-test.mdc"
        self.assertTrue(cursor_target.is_symlink())

        # Claude should NOT exist
        claude_target = self.project_root / ".claude" / "commands" / "leap-test.md"
        self.assertFalse(claude_target.exists())

    def test_install_skills_overwrite(self):
        """Should safely overwrite existing symlinks/files on subsequent runs."""
        skill_dir = self.skills_dir / "leap-test"
        skill_dir.mkdir(parents=True, exist_ok=True)
        skill_md = skill_dir / "SKILL.md"
        skill_md.write_text("---\nname: leap-test\n---\n# Original", encoding="utf-8")

        # Install first time
        install_skills_mod.install_skills(
            target_agent="gemini", 
            use_symlinks=True, 
            repo_root=self.project_root, 
            skills_dir=self.skills_dir
        )
        gemini_target = self.project_root / ".gemini" / "skills" / "leap-test" / "SKILL.md"
        self.assertTrue(gemini_target.is_symlink())

        # Modify source
        skill_md.write_text("---\nname: leap-test\n---\n# Updated", encoding="utf-8")

        # Install second time in copy mode to overwrite
        install_skills_mod.install_skills(
            target_agent="gemini", 
            use_symlinks=False, 
            repo_root=self.project_root, 
            skills_dir=self.skills_dir
        )
        self.assertTrue(gemini_target.exists())
        self.assertFalse(gemini_target.is_symlink())
        self.assertEqual(gemini_target.read_text(encoding="utf-8"), skill_md.read_text(encoding="utf-8"))

    def test_install_selective_agy(self):
        """Should project relative symlinks only into .agents/skills/ when targeting agy."""
        skill_dir = self.skills_dir / "leap-test"
        skill_dir.mkdir(parents=True, exist_ok=True)
        skill_md = skill_dir / "SKILL.md"
        skill_md.write_text("---\nname: leap-test\n---\n# Content", encoding="utf-8")

        buf = io.StringIO()
        with redirect_stdout(buf):
            install_skills_mod.install_skills(
                target_agent="agy",
                use_symlinks=True,
                repo_root=self.project_root,
                skills_dir=self.skills_dir
            )

        agy_target = self.project_root / ".agents" / "skills" / "leap-test" / "SKILL.md"
        self.assertTrue(agy_target.is_symlink(), "Target .agents/skills/leap-test/SKILL.md should be a symlink")

        resolved_path = Path(os.readlink(agy_target))
        self.assertFalse(resolved_path.is_absolute(), f"Symlink target {resolved_path} should be relative")
        self.assertEqual((agy_target.parent / resolved_path).resolve(), skill_md.resolve())

        self.assertFalse((self.project_root / ".gemini").exists(), ".gemini/ should not be created when targeting agy")
        self.assertFalse((self.project_root / ".cursor").exists(), ".cursor/ should not be created when targeting agy")
        self.assertIn("Done: successfully installed 1 skill projections.", buf.getvalue())

    def test_install_selective_antigravity_alias(self):
        """Should resolve 'antigravity' alias cleanly to .agents/skills/."""
        skill_dir = self.skills_dir / "leap-test"
        skill_dir.mkdir(parents=True, exist_ok=True)
        skill_md = skill_dir / "SKILL.md"
        skill_md.write_text("---\nname: leap-test\n---\n# Content", encoding="utf-8")

        buf = io.StringIO()
        with redirect_stdout(buf):
            install_skills_mod.install_skills(
                target_agent="antigravity",
                use_symlinks=True,
                repo_root=self.project_root,
                skills_dir=self.skills_dir
            )

        agy_target = self.project_root / ".agents" / "skills" / "leap-test" / "SKILL.md"
        self.assertTrue(agy_target.is_symlink(), "Alias 'antigravity' should project symlink to .agents/skills/")

        resolved_path = Path(os.readlink(agy_target))
        self.assertFalse(resolved_path.is_absolute(), f"Symlink target {resolved_path} should be relative")
        self.assertEqual((agy_target.parent / resolved_path).resolve(), skill_md.resolve())

        self.assertFalse((self.project_root / ".gemini").exists(), ".gemini/ should not be created for antigravity alias")
        self.assertFalse((self.project_root / ".cursor").exists(), ".cursor/ should not be created for antigravity alias")
        self.assertIn("Done: successfully installed 1 skill projections.", buf.getvalue())

    def test_install_comma_separated_gemini_and_agy(self):
        """Should project cleanly for comma-separated 'gemini, agy' without creating unrelated dirs."""
        skill_dir = self.skills_dir / "leap-test"
        skill_dir.mkdir(parents=True, exist_ok=True)
        skill_md = skill_dir / "SKILL.md"
        skill_md.write_text("---\nname: leap-test\n---\n# Content", encoding="utf-8")

        buf = io.StringIO()
        with redirect_stdout(buf):
            install_skills_mod.install_skills(
                target_agent="gemini, agy",
                use_symlinks=True,
                repo_root=self.project_root,
                skills_dir=self.skills_dir
            )

        gemini_target = self.project_root / ".gemini" / "skills" / "leap-test" / "SKILL.md"
        agy_target = self.project_root / ".agents" / "skills" / "leap-test" / "SKILL.md"

        self.assertTrue(gemini_target.is_symlink(), "Gemini target should be created")
        self.assertTrue(agy_target.is_symlink(), "Antigravity target should be created")
        self.assertFalse((self.project_root / ".cursor").exists(), ".cursor/ should not be created")
        self.assertIn("Done: successfully installed 2 skill projections.", buf.getvalue())

    def test_install_deduplicates_agy_and_antigravity_aliases(self):
        """Should deduplicate 'agy, antigravity' so each skill is projected into .agents/skills/ only once."""
        skill_dir = self.skills_dir / "leap-test"
        skill_dir.mkdir(parents=True, exist_ok=True)
        skill_md = skill_dir / "SKILL.md"
        skill_md.write_text("---\nname: leap-test\n---\n# Content", encoding="utf-8")

        buf = io.StringIO()
        with redirect_stdout(buf):
            install_skills_mod.install_skills(
                target_agent="agy, antigravity",
                use_symlinks=True,
                repo_root=self.project_root,
                skills_dir=self.skills_dir
            )
        output = buf.getvalue()

        agy_target = self.project_root / ".agents" / "skills" / "leap-test" / "SKILL.md"
        self.assertTrue(agy_target.is_symlink(), "Target .agents/skills/leap-test/SKILL.md should be a symlink")
        self.assertEqual(
            output.count("[agy] Linked leap-test/SKILL.md"),
            1,
            f"Expected exactly 1 projection line for agy, got output:\n{output}"
        )
        self.assertIn(
            "Done: successfully installed 1 skill projections.",
            output,
            "Deduplicated alias list should report exactly 1 installed projection"
        )

    def test_install_skills_overwrite_agy(self):
        """Should cleanly overwrite an existing agy symlink with a physical copy."""
        skill_dir = self.skills_dir / "leap-test"
        skill_dir.mkdir(parents=True, exist_ok=True)
        skill_md = skill_dir / "SKILL.md"
        skill_md.write_text("---\nname: leap-test\n---\n# Original", encoding="utf-8")

        with redirect_stdout(io.StringIO()):
            install_skills_mod.install_skills(
                target_agent="agy",
                use_symlinks=True,
                repo_root=self.project_root,
                skills_dir=self.skills_dir
            )
        agy_target = self.project_root / ".agents" / "skills" / "leap-test" / "SKILL.md"
        self.assertTrue(agy_target.is_symlink())

        skill_md.write_text("---\nname: leap-test\n---\n# Updated", encoding="utf-8")

        with redirect_stdout(io.StringIO()):
            install_skills_mod.install_skills(
                target_agent="agy",
                use_symlinks=False,
                repo_root=self.project_root,
                skills_dir=self.skills_dir
            )
        self.assertTrue(agy_target.exists())
        self.assertFalse(agy_target.is_symlink())
        self.assertEqual(agy_target.read_text(encoding="utf-8"), skill_md.read_text(encoding="utf-8"))

    def test_install_unknown_agent_lists_agy_and_antigravity(self):
        """Should exit non-zero for an unknown agent and mention agy and antigravity in supported output."""
        buf = io.StringIO()
        with self.assertRaises(SystemExit) as cm:
            with redirect_stdout(buf):
                install_skills_mod.install_skills(
                    target_agent="unknown-agent",
                    use_symlinks=True,
                    repo_root=self.project_root,
                    skills_dir=self.skills_dir
                )
        output = buf.getvalue()

        self.assertEqual(cm.exception.code, 1, "Unknown agent should exit with status code 1")
        self.assertIn("Unknown agent 'unknown-agent'", output)
        self.assertIn("agy", output, f"Error output should list 'agy': {output}")
        self.assertIn("antigravity", output, f"Error output should list 'antigravity': {output}")


if __name__ == "__main__":
    unittest.main()
