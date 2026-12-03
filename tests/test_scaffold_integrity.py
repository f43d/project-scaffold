"""Integrity checks for the project-scaffold convention.

Validates the contracts the scaffold relies on:
  1. opencode.jsonc parses as JSONC and has no V1 legacy top-level keys.
  2. .opencode/agents/*.md frontmatter is pure V2 (no V1 keys).
  3. .opencode/skills/*/SKILL.md has a valid kebab-case name and a description.
  4. root AGENTS.md is <= 150 lines and every path it names in backticks exists.
  5. No secrets / public IPs / credentials-in-URL are committed.

Stdlib-only: `unittest`, `json`, `re`, `ipaddress`, `pathlib`.
"""
import ipaddress
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

V1_TOP_LEVEL_KEYS = {"permission", "agent", "command"}
V1_AGENT_KEYS = {
    "tools", "allowed-tools", "permission", "prompt", "disable",
    "maxSteps", "temperature", "task", "bash",
}
KNOWN_EXT = (".md", ".py", ".jsonc", ".json", ".yml", ".yaml", ".sh", ".toml", ".txt")

SECRET_RE = re.compile(
    r"(?:api[_-]?key|secret|password|token|ghp_|github_pat_)\s*[:=]\s*['\"]?[^'\"\s]+",
    re.IGNORECASE,
)
# URL credentials: a "://" userinfo section ending at an "@". Compiled from two
# adjacent string literals so this file's own source does not trip the leak scan.
URL_CRED_RE = re.compile(r"://[^\s]*" r"@")
IPV4_RE = re.compile(r"\d{1,3}(?:\.\d{1,3}){3}")


def strip_jsonc(text):
    """Remove // and /* */ comments (string-aware) and trailing commas."""
    out = []
    i, n = 0, len(text)
    in_str = False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
            continue
        if c == '"':
            in_str = True
            out.append(c)
            i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] != "\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(c)
        i += 1
    s = "".join(out)
    return re.sub(r",\s*([}\]])", r"\1", s)


def load_jsonc(path):
    return json.loads(strip_jsonc(path.read_text()))


def frontmatter_block(path):
    """Return the raw frontmatter block (between leading --- markers), else ''."""
    lines = path.read_text().splitlines()
    if not lines or lines[0].strip() != "---":
        return ""
    block = []
    for line in lines[1:]:
        if line.strip() == "---":
            break
        block.append(line)
    return "\n".join(block)


def frontmatter_top_level_keys(path):
    keys = set()
    for line in frontmatter_block(path).splitlines():
        m = re.match(r"^([A-Za-z][A-Za-z0-9_-]*)\s*:", line)
        if m:
            keys.add(m.group(1))
    return keys


def frontmatter_value(path, key):
    for line in frontmatter_block(path).splitlines():
        m = re.match(r"^%s\s*:\s*(.*?)\s*$" % re.escape(key), line)
        if m:
            return m.group(1)
    return None


def inline_backtick_tokens(text):
    """Inline code tokens, excluding fenced code blocks."""
    text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    return re.findall(r"`([^`\n]+)`", text)


def is_private_ip(candidate):
    try:
        return not ipaddress.ip_address(candidate).is_global
    except ValueError:
        return True  # not a valid IP (octet > 255 etc.) -> not a public leak


class ScaffoldIntegrityTest(unittest.TestCase):

    def test_opencode_jsonc_valid_and_no_v1_keys(self):
        path = ROOT / "opencode.jsonc"
        self.assertTrue(path.exists(), "opencode.jsonc missing")
        data = load_jsonc(path)  # raises JSONDecodeError if malformed
        overlap = V1_TOP_LEVEL_KEYS & set(data.keys())
        self.assertEqual(overlap, set(), f"V1 top-level keys found: {overlap}")

    def test_agent_frontmatter_is_pure_v2(self):
        agents_dir = ROOT / ".opencode" / "agents"
        files = sorted(agents_dir.glob("*.md"))
        self.assertTrue(files, "no agent files found")
        for f in files:
            v1 = V1_AGENT_KEYS & frontmatter_top_level_keys(f)
            self.assertEqual(v1, set(), f"{f.name}: V1 frontmatter keys {v1}")

    def test_skill_frontmatter_valid(self):
        skills_dir = ROOT / ".opencode" / "skills"
        files = sorted(skills_dir.glob("*/SKILL.md"))
        self.assertTrue(files, "no skill SKILL.md files found")
        kebab = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
        for f in files:
            name = frontmatter_value(f, "name")
            desc = frontmatter_value(f, "description")
            self.assertIsNotNone(name, f"{f}: missing name")
            self.assertRegex(name, kebab, f"{f}: name not kebab-case")
            self.assertTrue(desc, f"{f}: missing/empty description")

    def test_agents_md_lines_and_paths(self):
        path = ROOT / "AGENTS.md"
        lines = path.read_text().splitlines()
        self.assertLessEqual(len(lines), 150, f"AGENTS.md is {len(lines)} lines (>150)")
        missing = []
        for token in inline_backtick_tokens(path.read_text()):
            if " " in token or token.startswith(("/", "~")):
                continue  # command or slash-command, not a path
            looks_like_path = "/" in token or token.endswith(KNOWN_EXT)
            if not looks_like_path:
                continue
            if not (ROOT / token).exists():
                missing.append(token)
        self.assertEqual(missing, [], f"AGENTS.md references missing paths: {missing}")

    def test_scaffold_version_marker_matches_changelog(self):
        marker = ROOT / "SCAFFOLD-VERSION"
        self.assertTrue(marker.exists(), "SCAFFOLD-VERSION missing")
        fields = dict(
            line.split("=", 1) for line in marker.read_text().splitlines() if "=" in line
        )
        self.assertEqual(
            set(fields),
            {"upstream", "version", "ref", "template", "instantiated"},
        )
        headings = re.findall(r"^## \[v([0-9.]+)\]", (ROOT / "CHANGELOG.md").read_text(), re.M)
        self.assertTrue(headings, "no versioned CHANGELOG heading found")
        self.assertEqual(fields["version"], headings[0], "marker version != newest CHANGELOG")

    def test_every_template_carries_the_provenance_block(self):
        templates = sorted((ROOT / "templates" / "agents").glob("AGENTS.*.md"))
        self.assertTrue(templates)
        for f in templates:
            self.assertIn("## Scaffold provenance & update check", f.read_text(), f"{f.name}")

    def test_no_secrets_or_public_ips(self):
        findings = []
        skip_dirs = {".git", "__pycache__", "tests", ".venv", "node_modules",
                     ".idea", ".vscode"}
        for p in ROOT.rglob("*"):
            if not p.is_file():
                continue
            if any(part in skip_dirs for part in p.parts):
                continue
            try:
                text = p.read_text()
            except (UnicodeDecodeError, OSError):
                continue
            rel = str(p.relative_to(ROOT))
            for m in SECRET_RE.finditer(text):
                line = text[:m.start()].count("\n") + 1
                findings.append(f"{rel}:{line}: secret-looking '{m.group(0)[:40]}'")
            for m in URL_CRED_RE.finditer(text):
                line = text[:m.start()].count("\n") + 1
                findings.append(f"{rel}:{line}: credentials in URL")
            for m in IPV4_RE.finditer(text):
                if not is_private_ip(m.group(0)):
                    line = text[:m.start()].count("\n") + 1
                    findings.append(f"{rel}:{line}: public IP '{m.group(0)}'")
        self.assertEqual(findings, [], "leak scan failed:\n" + "\n".join(findings))


if __name__ == "__main__":
    unittest.main()