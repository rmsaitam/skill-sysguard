from __future__ import annotations

import json
from pathlib import Path

import validate_plugin as vp


def codes(report: vp.Report) -> set[str]:
    return {issue.code for issue in report.errors}


def warnings(report: vp.Report) -> set[str]:
    return {issue.code for issue in report.warnings}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def save(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def test_valid_plugin(plugin_copy):
    report = vp.validate_plugin(plugin_copy)
    assert report.ok
    assert report.warnings == []
    assert report.stats["version"] == "0.1.0"
    assert report.stats["errors"] == 0


def test_main_and_json(plugin_copy, capsys):
    assert vp.main([str(plugin_copy)]) == 0
    assert "PASS" in capsys.readouterr().out
    assert vp.main([str(plugin_copy), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "pass"


def test_missing_and_empty_required_files(plugin_copy):
    (plugin_copy / "README.md").unlink()
    report = vp.validate_plugin(plugin_copy)
    assert "missing-file" in codes(report)

    (plugin_copy / "commands/sysguard.md").write_text("", encoding="utf-8")
    report = vp.validate_plugin(plugin_copy)
    assert "empty-file" in codes(report)


def test_json_loading_errors(plugin_copy):
    path = plugin_copy / "plugin.json"
    path.write_text("{", encoding="utf-8")
    assert "invalid-json" in codes(vp.validate_plugin(plugin_copy))

    path.write_text("[]", encoding="utf-8")
    assert "invalid-json-root" in codes(vp.validate_plugin(plugin_copy))

    path.write_text('{"name": "a", "name": "b"}', encoding="utf-8")
    assert "duplicate-json-key" in codes(vp.validate_plugin(plugin_copy))


def test_root_manifest_errors(plugin_copy):
    path = plugin_copy / "plugin.json"
    save(path, {"name": "other", "description": "short", "extra": True})
    report = vp.validate_plugin(plugin_copy)
    assert {"root-extra-key", "wrong-name"} <= codes(report)
    assert "invalid-manifest-value" in codes(report)

    save(path, {"$schema": "https://example.com/schema", "name": "sysguard", "description": "A sufficiently long description for the plugin root manifest."})
    assert "invalid-schema" in codes(vp.validate_plugin(plugin_copy))


def test_generic_manifest_errors(plugin_copy):
    path = plugin_copy / ".claude-plugin/plugin.json"
    data = load(path)
    data.update(
        {
            "name": "other",
            "version": "1.0",
            "description": "short",
            "license": "Apache-2.0",
            "author": {},
            "homepage": "not-a-url",
        }
    )
    save(path, data)
    report = vp.validate_plugin(plugin_copy)
    assert {"wrong-name", "invalid-version", "missing-license", "invalid-url"} <= codes(report)
    assert "invalid-manifest-value" in codes(report)
    assert "invalid-manifest-value" in codes(report)

    data = load(plugin_copy / ".claude-plugin/plugin.json")
    data["version"] = "9.9.9"
    data["author"] = "Plain Author"
    save(path, data)
    assert "version-mismatch" in codes(vp.validate_plugin(plugin_copy))

    data.pop("description")
    save(path, data)
    assert "missing-manifest-key" in codes(vp.validate_plugin(plugin_copy))


def test_claude_marketplace_errors(plugin_copy):
    path = plugin_copy / ".claude-plugin/marketplace.json"
    data = load(path)
    data.pop("$schema")
    data.pop("owner")
    data["name"] = "other"
    data["plugins"][0]["name"] = "other"
    data["plugins"][0]["description"] = "short"
    data["plugins"][0].pop("source")
    save(path, data)
    report = vp.validate_plugin(plugin_copy)
    assert {"missing-schema", "missing-owner", "wrong-name", "invalid-manifest-value", "missing-source"} <= codes(report)

    data["plugins"] = []
    save(path, data)
    assert "missing-plugins" in codes(vp.validate_plugin(plugin_copy))

    save(path, {"$schema": "https://anthropic.com/schema", "name": "sysguard", "owner": {"name": "x"}, "plugins": ["bad"]})
    assert "invalid-plugin-entry" in codes(vp.validate_plugin(plugin_copy))

    save(
        path,
        {
            "$schema": "https://anthropic.com/schema",
            "name": "sysguard",
            "owner": {"name": "x"},
            "plugins": [
                {
                    "name": "sysguard",
                    "description": "A sufficiently long marketplace description for testing.",
                    "source": {"source": "remote", "path": "../outside"},
                }
            ],
        },
    )
    report = vp.validate_plugin(plugin_copy)
    assert {"invalid-source", "path-escape"} <= codes(report)


def test_codex_manifest_errors(plugin_copy):
    path = plugin_copy / ".codex-plugin/plugin.json"
    data = load(path)
    data.pop("skills")
    data.pop("interface")
    save(path, data)
    assert {"missing-path", "missing-interface"} <= codes(vp.validate_plugin(plugin_copy))

    data = load(path)
    data["skills"] = "./missing"
    data["interface"] = {
        "displayName": "",
        "shortDescription": "",
        "longDescription": "",
        "developerName": "",
        "category": "",
        "capabilities": [],
        "defaultPrompt": [],
        "websiteURL": "bad",
        "brandColor": "green",
        "composerIcon": "./missing.svg",
        "logo": "./missing.svg",
        "screenshots": "none",
    }
    save(path, data)
    report = vp.validate_plugin(plugin_copy)
    assert {
        "missing-directory",
        "missing-capabilities",
        "missing-prompts",
        "invalid-brand-color",
        "missing-asset",
        "invalid-screenshots",
        "invalid-url",
    } <= codes(report)

    data["interface"]["defaultPrompt"] = ["ok", ""]
    data["interface"]["screenshots"] = []
    save(path, data)
    assert "invalid-prompt" in codes(vp.validate_plugin(plugin_copy))


def test_cursor_and_copilot_errors(plugin_copy):
    cursor = plugin_copy / ".cursor-plugin/plugin.json"
    data = load(cursor)
    data["skills"] = "./missing"
    data["commands"] = "./missing"
    data["logo"] = "./missing.svg"
    save(cursor, data)
    assert {"missing-directory", "missing-asset"} <= codes(vp.validate_plugin(plugin_copy))

    market = plugin_copy / ".cursor-plugin/marketplace.json"
    data = load(market)
    data.pop("owner")
    data.pop("metadata")
    data["plugins"][0]["source"] = "./missing"
    save(market, data)
    report = vp.validate_plugin(plugin_copy)
    assert {"missing-owner", "missing-metadata", "missing-directory"} <= codes(report)

    copilot = plugin_copy / ".github/plugin/marketplace.json"
    data = load(copilot)
    data.pop("owner")
    data.pop("metadata")
    data["plugins"][0]["version"] = "9.9.9"
    save(copilot, data)
    report = vp.validate_plugin(plugin_copy)
    assert {"missing-owner", "missing-metadata", "version-mismatch"} <= codes(report)

    data["metadata"] = {"version": "1.0.0", "description": "short"}
    data["plugins"][0]["source"] = "./missing"
    save(copilot, data)
    report = vp.validate_plugin(plugin_copy)
    assert {"version-mismatch", "invalid-manifest-value", "missing-directory"} <= codes(report)


def test_codex_marketplace_errors(plugin_copy):
    path = plugin_copy / ".agents/plugins/marketplace.json"
    data = load(path)
    data.pop("interface")
    plugin = data["plugins"][0]
    plugin.pop("policy")
    plugin.pop("category")
    plugin["source"] = {"source": "local", "path": "./missing"}
    save(path, data)
    report = vp.validate_plugin(plugin_copy)
    assert {"missing-interface", "missing-policy", "invalid-manifest-value", "missing-directory"} <= codes(report)

    data["interface"] = {"displayName": "x"}
    data["plugins"][0]["policy"] = {"installation": "NOPE", "authentication": "NOPE"}
    data["plugins"][0]["category"] = "Dev"
    save(path, data)
    assert "invalid-policy" in codes(vp.validate_plugin(plugin_copy))


def test_skill_errors(plugin_copy):
    path = plugin_copy / "skills/sysguard/SKILL.md"
    original = path.read_text(encoding="utf-8")

    path.write_text("# no frontmatter\n", encoding="utf-8")
    assert "missing-frontmatter" in codes(vp.validate_plugin(plugin_copy))

    path.write_text(original.replace("name: sysguard", "name: other", 1), encoding="utf-8")
    assert "wrong-name" in codes(vp.validate_plugin(plugin_copy))

    path.write_text(original.replace("license: MIT", "license: Apache", 1), encoding="utf-8")
    assert "missing-license" in codes(vp.validate_plugin(plugin_copy))

    path.write_text(original.replace('version: "0.1.0"', 'version: "9.9.9"', 1), encoding="utf-8")
    assert "version-mismatch" in codes(vp.validate_plugin(plugin_copy))

    path.write_text(original.replace("  author: Reginaldo (rmsaitam)\n", "", 1), encoding="utf-8")
    assert "missing-author" in codes(vp.validate_plugin(plugin_copy))

    path.write_text(original.replace("[Light-Hand Protocol](references/protocol.md)", "[missing](references/missing.md)", 1), encoding="utf-8")
    assert "missing-reference" in codes(vp.validate_plugin(plugin_copy))

    path.write_text(original.replace("JSONL", "structured"), encoding="utf-8")
    assert "missing-skill-content" in codes(vp.validate_plugin(plugin_copy))

    description_line = next(line for line in original.splitlines() if line.startswith("description:"))
    path.write_text(original.replace(description_line, "description: 'Short'", 1), encoding="utf-8")
    assert "weak-description" in codes(vp.validate_plugin(plugin_copy))


def test_openai_and_svg_errors(plugin_copy):
    path = plugin_copy / "agents/openai.yaml"
    path.write_text("interface:\n  short_description: x\n  default_prompt: \"no skill\"\n", encoding="utf-8")
    report = vp.validate_plugin(plugin_copy)
    assert {"missing-openai-field", "missing-skill-invocation"} <= codes(report)

    svg = plugin_copy / "assets/icon.svg"
    svg.write_text("not xml", encoding="utf-8")
    assert "invalid-svg" in codes(vp.validate_plugin(plugin_copy))
    svg.write_text("<div/>", encoding="utf-8")
    assert "invalid-svg" in codes(vp.validate_plugin(plugin_copy))


def test_command_errors(plugin_copy):
    path = plugin_copy / "commands/sysguard-disk.md"
    original = path.read_text(encoding="utf-8")

    path.write_text("# no frontmatter\n", encoding="utf-8")
    assert "missing-frontmatter" in codes(vp.validate_plugin(plugin_copy))

    description_line = next(line for line in original.splitlines() if line.startswith("description:"))
    path.write_text(original.replace(description_line, "description: Short", 1), encoding="utf-8")
    report = vp.validate_plugin(plugin_copy)
    assert "weak-description" in codes(report)

    path.write_text(original.replace("argument-hint: ", "hint: ", 1), encoding="utf-8")
    assert "missing-argument-hint" in codes(vp.validate_plugin(plugin_copy))

    path.write_text(original.replace("zpool", "pool"), encoding="utf-8")
    assert "missing-command-content" in codes(vp.validate_plugin(plugin_copy))


def test_docs_errors(plugin_copy):
    (plugin_copy / "LICENSE").write_text("# Not MIT\n", encoding="utf-8")
    (plugin_copy / "Makefile").write_text("test:\n\tpytest\n", encoding="utf-8")
    (plugin_copy / ".github/workflows/ci.yml").write_text("name: CI\n", encoding="utf-8")
    (plugin_copy / ".gitignore").write_text("cache\n", encoding="utf-8")
    readme = plugin_copy / "README.md"
    readme.write_text("# SysGuard\n\nInstall and run.\n", encoding="utf-8")
    report = vp.validate_plugin(plugin_copy)
    assert {
        "invalid-license",
        "missing-make-target",
        "missing-ci-step",
        "missing-gitignore",
        "missing-readme-content",
    } <= codes(report)


def test_placeholder_warning_and_strict(plugin_copy):
    path = plugin_copy / ".claude-plugin/plugin.json"
    data = load(path)
    data["homepage"] = "https://your-org.example/sysguard"
    save(path, data)
    report = vp.validate_plugin(plugin_copy)
    assert report.ok
    assert "placeholder-url" in warnings(report)
    assert vp.main([str(plugin_copy), "--strict"]) == 1

    readme = plugin_copy / "README.md"
    readme.write_text(readme.read_text(encoding="utf-8") + "\nTODO\n", encoding="utf-8")
    assert "placeholder" in codes(vp.validate_plugin(plugin_copy))


def test_scan_placeholders_ignores_code_and_tests(plugin_copy):
    checklist = plugin_copy / "skills/sysguard/references/validation-checklist.md"
    checklist.write_text("No `TODO` or `FIXME` in inline code.\n\n```\nTODO\n```\n", encoding="utf-8")
    report = vp.validate_plugin(plugin_copy)
    assert report.ok

    test_file = plugin_copy / "tests/fixtures/placeholder.md"
    test_file.write_text("TODO\n", encoding="utf-8")
    assert vp.validate_plugin(plugin_copy).ok
