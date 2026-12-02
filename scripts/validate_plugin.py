#!/usr/bin/env python3
"""Validate the SysGuard plugin structure."""
from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse

PLUGIN_NAME = "sysguard"
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
BRAND_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
PLACEHOLDER_RE = re.compile(
    r"\b(?:TODO|TBD|FIXME)\b|\[insert\b|<insert\b|\[placeholder\b|<placeholder\b",
    re.IGNORECASE,
)
FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)
YAML_PAIR_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_-]*):\s*(.*?)\s*$")

COMMANDS = {
    "sysguard.md": "Light-Hand Protocol",
    "sysguard-report-only.md": "report-only",
    "sysguard-audit.md": "audit_skill.py",
    "sysguard-disk.md": "zpool",
    "sysguard-memory.md": "swap",
    "sysguard-initialize.md": "rc.conf",
    "sysguard-power.md": "pmset",
    "sysguard-apps.md": "pkg audit",
    "sysguard-driver.md": "kldstat",
    "sysguard-printer.md": "lpstat",
    "sysguard-network.md": "drill",
    "sysguard-security.md": "pfctl",
    "sysguard-backup.md": "snapshot",
    "sysguard-undo.md": "undo-plan",
}
REFERENCES = (
    "protocol.md",
    "environment-detection.md",
    "capabilities.md",
    "report-template.md",
    "validation-checklist.md",
    "security-audit.md",
    "undo-workflow.md",
)
SCRIPT_FILES = (
    "sysguard_log.py",
    "detect_environment.py",
    "audit_skill.py",
    "validate_report.py",
    "render_report.py",
)
REQUIRED_FILES = (
    "plugin.json",
    ".claude-plugin/plugin.json",
    ".claude-plugin/marketplace.json",
    ".codex-plugin/plugin.json",
    ".cursor-plugin/plugin.json",
    ".cursor-plugin/marketplace.json",
    ".github/plugin/marketplace.json",
    ".agents/plugins/marketplace.json",
    "agents/openai.yaml",
    "assets/icon.svg",
    "assets/logo.svg",
    "skills/sysguard/SKILL.md",
    *(f"commands/{name}" for name in COMMANDS),
    *(f"skills/sysguard/references/{name}" for name in REFERENCES),
    *(f"skills/sysguard/scripts/{name}" for name in SCRIPT_FILES),
    "scripts/validate_plugin.py",
    "tests/conftest.py",
    "tests/test_sysguard_log.py",
    "tests/test_validate_report.py",
    "tests/test_detect_environment.py",
    "tests/test_audit_skill.py",
    "tests/test_validate_plugin.py",
    "tests/fixtures/valid_sysguard_report.md",
    "README.md",
    "LICENSE",
    "Makefile",
    "pyproject.toml",
    ".gitignore",
    ".github/workflows/ci.yml",
)
SCAN_SUFFIXES = {".md", ".json", ".yaml", ".yml", ".toml"}
EXCLUDED_PARTS = {".git", ".pytest_cache", "__pycache__", ".venv", "tests", "fixtures"}


class DuplicateKeyError(ValueError):
    pass


@dataclass
class Issue:
    level: str
    code: str
    message: str
    location: str = ""


@dataclass
class Report:
    errors: list[Issue] = field(default_factory=list)
    warnings: list[Issue] = field(default_factory=list)
    stats: dict[str, object] = field(default_factory=dict)

    def error(self, code: str, message: str, location: str = "") -> None:
        self.errors.append(Issue("error", code, message, location))

    def warning(self, code: str, message: str, location: str = "") -> None:
        self.warnings.append(Issue("warning", code, message, location))

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict[str, object]:
        return {
            "status": "pass" if self.ok else "fail",
            "stats": self.stats,
            "errors": [issue.__dict__ for issue in self.errors],
            "warnings": [issue.__dict__ for issue in self.warnings],
        }


def unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateKeyError(key)
        result[key] = value
    return result


def load_json(path: Path, report: Report) -> dict[str, object] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    except FileNotFoundError:
        report.error("missing-file", f"Missing file: {path}", str(path))
        return None
    except DuplicateKeyError as error:
        report.error("duplicate-json-key", f"Duplicate JSON key {error} in {path}.", str(path))
        return None
    except json.JSONDecodeError as error:
        report.error("invalid-json", f"Invalid JSON in {path}: {error}.", str(path))
        return None
    except OSError as error:
        report.error("unreadable-file", f"Cannot read {path}: {error}", str(path))
        return None
    if not isinstance(data, dict):
        report.error("invalid-json-root", f"{path} must contain a JSON object.", str(path))
        return None
    return data


def read_text(path: Path, report: Report) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        report.error("missing-file", f"Missing file: {path}", str(path))
    except OSError as error:
        report.error("unreadable-file", f"Cannot read {path}: {error}", str(path))
    return ""


def expected_version(root: Path, report: Report) -> str:
    data = load_json(root / ".claude-plugin/plugin.json", report)
    if data is None:
        return ""
    version = data.get("version")
    if not isinstance(version, str) or not version.strip():
        report.error("invalid-version", ".claude-plugin/plugin.json must declare a version.")
        return ""
    return version.strip()


def require_keys(data: dict[str, object], keys: Iterable[str], location: str, report: Report) -> None:
    for key in keys:
        if key not in data or data[key] in ("", None, [], {}):
            report.error("missing-manifest-key", f"{location} is missing {key}.", location)


def require_string(
    data: dict[str, object],
    key: str,
    location: str,
    report: Report,
    minimum: int = 1,
) -> str:
    value = data.get(key)
    if not isinstance(value, str) or len(value.strip()) < minimum:
        report.error(
            "invalid-manifest-value",
            f"{location} needs a string {key} of at least {minimum} characters.",
            location,
        )
        return ""
    return value.strip()


def check_url(value: str, location: str, report: Report) -> None:
    if not value:
        return
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        report.error("invalid-url", f"{location} contains an invalid URL: {value}.", location)
    if "your-org" in value:
        report.warning("placeholder-url", f"{location} still contains a placeholder URL.", location)


def check_relative_path(
    root: Path,
    value: object,
    location: str,
    report: Report,
    expect_directory: bool = False,
) -> Path | None:
    if not isinstance(value, str) or not value.strip():
        report.error("missing-path", f"{location} needs a path.", location)
        return None
    candidate = (root / value).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError:
        report.error("path-escape", f"{location} points outside the plugin root.", location)
        return None
    if expect_directory and not candidate.is_dir():
        report.error("missing-directory", f"{location} points to missing directory {value}.", location)
        return None
    if not expect_directory and not candidate.is_file():
        report.error("missing-asset", f"{location} points to missing file {value}.", location)
        return None
    return candidate


def check_required_files(root: Path, report: Report) -> None:
    for relative in REQUIRED_FILES:
        path = root / relative
        if not path.is_file():
            report.error("missing-file", f"Missing required file: {relative}.", relative)
            continue
        try:
            if path.stat().st_size == 0:
                report.error("empty-file", f"Required file is empty: {relative}.", relative)
        except OSError as error:
            report.error("unreadable-file", f"Cannot inspect {relative}: {error}.", relative)


def check_root_manifest(root: Path, report: Report) -> None:
    data = load_json(root / "plugin.json", report)
    if data is None:
        return
    allowed = {"$schema", "name", "description"}
    extra = sorted(set(data) - allowed)
    if extra:
        report.error("root-extra-key", f"Root plugin.json has unexpected keys: {', '.join(extra)}.", "plugin.json")
    schema = require_string(data, "$schema", "plugin.json", report)
    if schema and not schema.startswith("https://antigravity.google/schemas/"):
        report.error("invalid-schema", "Root plugin.json has an unexpected schema URL.", "plugin.json")
    name = require_string(data, "name", "plugin.json", report)
    if name and name != PLUGIN_NAME:
        report.error("wrong-name", f"Root plugin name must be {PLUGIN_NAME}.", "plugin.json")
    require_string(data, "description", "plugin.json", report, minimum=30)


def check_generic_manifest(
    root: Path,
    relative: str,
    report: Report,
    version: str,
    require_license: bool = True,
) -> dict[str, object] | None:
    data = load_json(root / relative, report)
    if data is None:
        return None
    require_keys(data, ("name", "version", "description"), relative, report)
    name = require_string(data, "name", relative, report)
    if name and name != PLUGIN_NAME:
        report.error("wrong-name", f"{relative} name must be {PLUGIN_NAME}.", relative)
    manifest_version = require_string(data, "version", relative, report)
    if manifest_version:
        if not SEMVER_RE.match(manifest_version):
            report.error("invalid-version", f"{relative} version must be semantic.", relative)
        if version and manifest_version != version:
            report.error("version-mismatch", f"{relative} version {manifest_version} does not match {version}.", relative)
    require_string(data, "description", relative, report, minimum=30)
    if require_license and data.get("license") != "MIT":
        report.error("missing-license", f"{relative} must declare the MIT license.", relative)
    author = data.get("author")
    if isinstance(author, dict):
        require_string(author, "name", f"{relative}:author", report)
        check_url(str(author.get("url", "")), f"{relative}:author", report)
    elif isinstance(author, str) and author.strip():
        pass
    else:
        report.error("missing-author", f"{relative} needs an author.", relative)
    for key in ("homepage", "repository"):
        if key in data:
            check_url(str(data[key]), f"{relative}:{key}", report)
    return data


def check_marketplace_common(
    root: Path, relative: str, report: Report
) -> tuple[dict[str, object] | None, list[object]]:
    data = load_json(root / relative, report)
    if data is None:
        return None, []
    name = require_string(data, "name", relative, report)
    if name and name != PLUGIN_NAME:
        report.error("wrong-name", f"{relative} marketplace name must be {PLUGIN_NAME}.", relative)
    plugins = data.get("plugins")
    if not isinstance(plugins, list) or not plugins:
        report.error("missing-plugins", f"{relative} needs a non-empty plugins list.", relative)
        return data, []
    for index, plugin in enumerate(plugins):
        location = f"{relative}:plugins[{index}]"
        if not isinstance(plugin, dict):
            report.error("invalid-plugin-entry", f"{location} must be an object.", location)
            continue
        plugin_name = require_string(plugin, "name", location, report)
        if plugin_name and plugin_name != PLUGIN_NAME:
            report.error("wrong-name", f"{location} name must be {PLUGIN_NAME}.", location)
        require_string(plugin, "description", location, report, minimum=30)
    return data, plugins


def check_marketplace_source(
    root: Path, plugin: dict[str, object], location: str, report: Report
) -> None:
    source = plugin.get("source")
    if isinstance(source, str):
        check_relative_path(root, source, f"{location}:source", report, expect_directory=True)
    elif isinstance(source, dict):
        if source.get("source") != "local":
            report.error("invalid-source", f"{location} source must be local.", location)
        check_relative_path(root, source.get("path"), f"{location}:source.path", report, expect_directory=True)
    else:
        report.error("missing-source", f"{location} needs a source.", location)


def check_claude(root: Path, report: Report, version: str) -> None:
    check_generic_manifest(root, ".claude-plugin/plugin.json", report, version)
    data, plugins = check_marketplace_common(root, ".claude-plugin/marketplace.json", report)
    if data is not None:
        schema = data.get("$schema")
        if not isinstance(schema, str) or "anthropic.com" not in schema:
            report.error("missing-schema", "Claude marketplace needs the Claude marketplace schema.")
        owner = data.get("owner")
        if not isinstance(owner, dict) or not owner.get("name"):
            report.error("missing-owner", "Claude marketplace needs an owner name.")
        else:
            check_url(str(owner.get("url", "")), "Claude marketplace owner", report)
    for index, plugin in enumerate(plugins):
        if isinstance(plugin, dict):
            check_marketplace_source(root, plugin, f".claude-plugin/marketplace.json:plugins[{index}]", report)


def check_codex(root: Path, report: Report, version: str) -> None:
    data = check_generic_manifest(root, ".codex-plugin/plugin.json", report, version)
    if data is None:
        return
    check_relative_path(root, data.get("skills"), "Codex manifest skills", report, expect_directory=True)
    interface = data.get("interface")
    if not isinstance(interface, dict):
        report.error("missing-interface", "Codex manifest needs an interface object.")
        return
    location = ".codex-plugin/plugin.json:interface"
    for key in ("displayName", "shortDescription", "longDescription", "developerName", "category"):
        require_string(interface, key, location, report)
    capabilities = interface.get("capabilities")
    if not isinstance(capabilities, list) or not capabilities:
        report.error("missing-capabilities", f"{location} needs capabilities.", location)
    prompts = interface.get("defaultPrompt")
    if not isinstance(prompts, list) or not prompts:
        report.error("missing-prompts", f"{location} needs default prompts.", location)
    elif any(not isinstance(prompt, str) or not prompt.strip() for prompt in prompts):
        report.error("invalid-prompt", f"{location} has an invalid default prompt.", location)
    check_url(str(interface.get("websiteURL", "")), f"{location}:websiteURL", report)
    if not BRAND_COLOR_RE.match(str(interface.get("brandColor", ""))):
        report.error("invalid-brand-color", f"{location} brandColor must be a hex color.", location)
    for key in ("composerIcon", "logo"):
        check_relative_path(root, interface.get(key), f"{location}:{key}", report)
    if not isinstance(interface.get("screenshots"), list):
        report.error("invalid-screenshots", f"{location} screenshots must be a list.", location)


def check_cursor(root: Path, report: Report, version: str) -> None:
    data = check_generic_manifest(root, ".cursor-plugin/plugin.json", report, version)
    if data is not None:
        check_relative_path(root, data.get("skills"), "Cursor manifest skills", report, expect_directory=True)
        check_relative_path(root, data.get("commands"), "Cursor manifest commands", report, expect_directory=True)
        check_relative_path(root, data.get("logo"), "Cursor manifest logo", report)
    marketplace, plugins = check_marketplace_common(root, ".cursor-plugin/marketplace.json", report)
    if marketplace is not None:
        owner = marketplace.get("owner")
        if not isinstance(owner, dict) or not owner.get("name"):
            report.error("missing-owner", "Cursor marketplace needs an owner name.")
        metadata = marketplace.get("metadata")
        if not isinstance(metadata, dict) or not metadata.get("description"):
            report.error("missing-metadata", "Cursor marketplace needs metadata.description.")
    for index, plugin in enumerate(plugins):
        if isinstance(plugin, dict):
            check_marketplace_source(root, plugin, f".cursor-plugin/marketplace.json:plugins[{index}]", report)


def check_copilot(root: Path, report: Report, version: str) -> None:
    data, plugins = check_marketplace_common(root, ".github/plugin/marketplace.json", report)
    if data is not None:
        owner = data.get("owner")
        if not isinstance(owner, dict) or not owner.get("name"):
            report.error("missing-owner", "Copilot marketplace needs an owner name.")
        metadata = data.get("metadata")
        if not isinstance(metadata, dict):
            report.error("missing-metadata", "Copilot marketplace needs metadata.")
        else:
            if version and str(metadata.get("version", "")) != version:
                report.error("version-mismatch", "Copilot marketplace version does not match.")
            require_string(metadata, "description", "Copilot marketplace metadata", report, minimum=30)
    for index, plugin in enumerate(plugins):
        if isinstance(plugin, dict):
            location = f".github/plugin/marketplace.json:plugins[{index}]"
            if version and str(plugin.get("version", "")) != version:
                report.error("version-mismatch", f"{location} version does not match.", location)
            check_marketplace_source(root, plugin, location, report)


def check_codex_marketplace(root: Path, report: Report) -> None:
    data, plugins = check_marketplace_common(root, ".agents/plugins/marketplace.json", report)
    if data is not None:
        interface = data.get("interface")
        if not isinstance(interface, dict) or not interface.get("displayName"):
            report.error("missing-interface", "Codex marketplace needs interface.displayName.")
    for index, plugin in enumerate(plugins):
        if not isinstance(plugin, dict):
            continue
        location = f".agents/plugins/marketplace.json:plugins[{index}]"
        check_marketplace_source(root, plugin, location, report)
        policy = plugin.get("policy")
        if not isinstance(policy, dict):
            report.error("missing-policy", f"{location} needs a policy.", location)
        else:
            if policy.get("installation") != "AVAILABLE":
                report.error("invalid-policy", f"{location} installation policy must be AVAILABLE.", location)
            if policy.get("authentication") != "ON_INSTALL":
                report.error("invalid-policy", f"{location} authentication policy must be ON_INSTALL.", location)
        require_string(plugin, "category", location, report)


def parse_frontmatter(text: str) -> dict[str, str] | None:
    match = FRONTMATTER_RE.match(text)
    if not match:
        return None
    values: dict[str, str] = {}
    for line in match.group(1).splitlines():
        pair = YAML_PAIR_RE.match(line)
        if pair:
            values[pair.group(1)] = pair.group(2).strip().strip('"')
    return values


def check_skill(root: Path, report: Report, version: str) -> None:
    relative = "skills/sysguard/SKILL.md"
    text = read_text(root / relative, report)
    if not text:
        return
    frontmatter = parse_frontmatter(text)
    if frontmatter is None:
        report.error("missing-frontmatter", f"{relative} needs YAML frontmatter.", relative)
        return
    if frontmatter.get("name") != PLUGIN_NAME:
        report.error("wrong-name", f"{relative} frontmatter name must be {PLUGIN_NAME}.", relative)
    description = frontmatter.get("description", "")
    if len(description) < 80:
        report.error("weak-description", f"{relative} description is too short.", relative)
    if frontmatter.get("license") != "MIT":
        report.error("missing-license", f"{relative} must declare the MIT license.", relative)
    if version and frontmatter.get("version") != version:
        report.error("version-mismatch", f"{relative} version does not match {version}.", relative)
    if not frontmatter.get("author"):
        report.error("missing-author", f"{relative} needs an author.", relative)
    for link in re.findall(r"\[[^\]]+\]\(([^)\s]+)\)", text):
        if link.startswith(("http://", "https://", "#", "mailto:")):
            continue
        if not ((root / relative).parent / link).exists():
            report.error("missing-reference", f"{relative} references missing {link}.", relative)
    for required in (
        "sysguard_log.py",
        "validate_report.py",
        "detect_environment.py",
        "audit_skill.py",
        "render_report.py",
        "~/.sysguard",
        "JSONL",
        "Windows",
        "macOS",
        "Linux",
        "FreeBSD",
        "reversible",
        "item-by-item",
        "snapshot",
        "report-only",
        "undo",
        "Light-Hand Protocol",
        "SG-YYYYMMDD-NNN",
    ):
        if required not in text:
            report.error("missing-skill-content", f"{relative} must mention {required}.", relative)


def check_openai_yaml(root: Path, report: Report) -> None:
    relative = "agents/openai.yaml"
    text = read_text(root / relative, report)
    if not text:
        return
    values: dict[str, str] = {}
    for line in text.splitlines():
        pair = YAML_PAIR_RE.match(line)
        if pair:
            values[pair.group(1)] = pair.group(2).strip().strip('"')
    for key in ("display_name", "short_description", "default_prompt"):
        if not values.get(key):
            report.error("missing-openai-field", f"{relative} needs {key}.", relative)
    if f"${PLUGIN_NAME}" not in values.get("default_prompt", ""):
        report.error("missing-skill-invocation", f"{relative} default_prompt must invoke ${PLUGIN_NAME}.", relative)


def check_svg(root: Path, relative: str, report: Report) -> None:
    path = root / relative
    if not path.is_file():
        return
    try:
        tree = ET.parse(path)
    except ET.ParseError as error:
        report.error("invalid-svg", f"{relative} is not valid XML: {error}.", relative)
        return
    if tree.getroot().tag.split("}")[-1] != "svg":
        report.error("invalid-svg", f"{relative} root element must be svg.", relative)


def check_command(root: Path, relative: str, report: Report, expected_text: str) -> None:
    text = read_text(root / relative, report)
    if not text:
        return
    frontmatter = parse_frontmatter(text)
    if frontmatter is None:
        report.error("missing-frontmatter", f"{relative} needs command frontmatter.", relative)
        return
    if len(frontmatter.get("description", "")) < 20:
        report.error("weak-description", f"{relative} needs a useful description.", relative)
    if not frontmatter.get("argument-hint"):
        report.error("missing-argument-hint", f"{relative} needs an argument hint.", relative)
    for required in (PLUGIN_NAME, expected_text):
        if required not in text:
            report.error("missing-command-content", f"{relative} must mention {required}.", relative)


def check_commands(root: Path, report: Report) -> None:
    for name, expected in COMMANDS.items():
        check_command(root, f"commands/{name}", report, expected)


def check_docs(root: Path, report: Report) -> None:
    readme = read_text(root / "README.md", report)
    for required in (
        "SysGuard",
        "Install",
        "~/.sysguard",
        "JSONL",
        "Windows",
        "macOS",
        "Linux",
        "FreeBSD",
        "reversible",
        "sysguard_log.py",
        "validate_report.py",
        "audit_skill.py",
        "detect_environment.py",
        "MIT",
        "report-only",
        "undo",
    ):
        if required not in readme:
            report.error("missing-readme-content", f"README.md must mention {required}.", "README.md")
    license_text = read_text(root / "LICENSE", report)
    if not license_text.startswith("MIT License"):
        report.error("invalid-license", "LICENSE must start with 'MIT License'.", "LICENSE")
    if "Copyright (c) 2026" not in license_text:
        report.error("invalid-license", "LICENSE needs the 2026 copyright line.", "LICENSE")
    makefile = read_text(root / "Makefile", report)
    for target in ("test:", "coverage:", "validate:"):
        if target not in makefile:
            report.error("missing-make-target", f"Makefile is missing the {target} target.", "Makefile")
    ci = read_text(root / ".github/workflows/ci.yml", report)
    for required in ("pytest", "validate_plugin.py", "coverage"):
        if required not in ci:
            report.error("missing-ci-step", f"CI workflow must run {required}.", ".github/workflows/ci.yml")
    gitignore = read_text(root / ".gitignore", report)
    for required in (".coverage", ".env"):
        if required not in gitignore:
            report.error("missing-gitignore", f".gitignore must ignore {required}.", ".gitignore")


def strip_fenced_code(text: str) -> str:
    return re.sub(r"(?ms)^```.*?^```\s*$", "", text)


def strip_inline_code(text: str) -> str:
    return re.sub(r"`[^`\n]+`", "", text)


def strip_comments(text: str) -> str:
    return re.sub(r"(?s)<!--.*?-->", "", text)


def scan_placeholders(root: Path, report: Report) -> None:
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix not in SCAN_SUFFIXES:
            continue
        if any(part in EXCLUDED_PARTS for part in path.parts):
            continue
        relative = path.relative_to(root)
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        cleaned = strip_inline_code(strip_fenced_code(strip_comments(text)))
        for match in PLACEHOLDER_RE.finditer(cleaned):
            line = cleaned.count("\n", 0, match.start()) + 1
            report.error(
                "placeholder",
                f"{relative} contains unresolved placeholder {match.group(0)!r}.",
                f"{relative}:{line}",
            )
        if path.suffix == ".json":
            load_json(path, report)


def validate_plugin(root: Path = Path("."), strict: bool = False) -> Report:
    root = root.resolve()
    report = Report()
    check_required_files(root, report)
    version = expected_version(root, report)
    report.stats["version"] = version
    if version and not SEMVER_RE.match(version):
        report.error("invalid-version", ".claude-plugin/plugin.json version must be semantic.")
    check_root_manifest(root, report)
    check_claude(root, report, version)
    check_codex(root, report, version)
    check_cursor(root, report, version)
    check_copilot(root, report, version)
    check_codex_marketplace(root, report)
    check_skill(root, report, version)
    check_openai_yaml(root, report)
    check_svg(root, "assets/icon.svg", report)
    check_svg(root, "assets/logo.svg", report)
    check_commands(root, report)
    check_docs(root, report)
    scan_placeholders(root, report)
    report.stats["errors"] = len(report.errors)
    report.stats["warnings"] = len(report.warnings)
    report.stats["strict"] = strict
    return report


def format_issue(issue: Issue) -> str:
    location = f" ({issue.location})" if issue.location else ""
    return f"[{issue.level.upper()}] {issue.code}: {issue.message}{location}"


def print_report(report: Report, as_json: bool) -> None:
    if as_json:
        print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
        return
    for issue in report.errors:
        print(format_issue(issue), file=sys.stderr)
    for issue in report.warnings:
        print(format_issue(issue), file=sys.stderr)
    print(
        f"{'PASS' if report.ok else 'FAIL'}: plugin version {report.stats.get('version') or 'unknown'}, "
        f"{report.stats.get('errors', 0)} errors, {report.stats.get('warnings', 0)} warnings."
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate the SysGuard plugin structure.")
    parser.add_argument("root", nargs="?", default=".", help="Plugin repository root")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as failures")
    parser.add_argument("--json", action="store_true", help="Emit a JSON report")
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    args = build_parser().parse_args(list(argv) if argv is not None else None)
    report = validate_plugin(Path(args.root), strict=args.strict)
    print_report(report, args.json)
    if report.errors:
        return 1
    if args.strict and report.warnings:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
