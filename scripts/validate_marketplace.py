"""Validate catalog consistency and packaged skill entrypoints."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def validate():
    codex = read(ROOT / ".agents/plugins/marketplace.json")
    claude = read(ROOT / ".claude-plugin/marketplace.json")
    assert codex["name"] == claude["name"]
    def catalog(data, is_codex):
        result = {}
        for item in data["plugins"]:
            name = item["name"]
            assert name not in result, name
            source = item["source"]["path"] if is_codex else item["source"]
            path = (ROOT / source).resolve()
            assert path.is_relative_to(ROOT / "plugins"), source
            manifest = read(path / (".codex-plugin" if is_codex else ".claude-plugin") / "plugin.json")
            assert manifest["name"] == name, name
            skills = list((path / "skills").glob("*/SKILL.md"))
            assert skills, name
            for skill in skills:
                assert skill.read_text(encoding="utf-8").startswith("---\n"), skill
            result[name] = (path, manifest["version"])
        return result
    assert catalog(codex, True) == catalog(claude, False)
    print("Marketplace catalogs consistent")

if __name__ == "__main__":
    validate()
