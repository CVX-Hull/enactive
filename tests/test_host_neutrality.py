"""Code-level and executable-prompt host/game neutrality checks.

Checks scoped harness/tools code (outside host adapters) and executable LLM
prompts for coding-agent, provider, model and player-host names, and checks
shared evaluation, spectator and curator paths for game-specific vocabulary.
General Markdown prose and filenames are excluded from this automatic regex
scan (C-BOUNDARY narrowed under Milestone #19, #1740).
"""

from pathlib import Path
import re

import frontmatter

ROOT = Path(__file__).resolve().parents[1]
PRODUCT = re.compile(r"\bPi\b|pi-player-host|pi-agent-core|pi-ai\b|pi-mcp|earendil|[Cc]odex|CODEX|[Cc]laude|CLAUDE")
PROVIDER = re.compile(r"[Oo]pen[Rr]outer|OPENROUTER|[Aa]nthropic|ANTHROPIC|[Oo]pen[Aa][Ii]|OPENAI|\b[Gg][Pp][Tt]-|\b[Gg]emini\b"
                      r"|\b[Oo]pus\b|\b[Tt]erra\b|\bSonnet\b|\bHaiku\b")
CITATIONS = re.compile(r"\[[^\]]*\]\(https?://[^)]*\)|\]\([^)]*\)|https?://\S+")
SOURCE_ADAPTERS = ("tools/player_host/", "tools/curator_host/")
CURATOR_PROMPTS = ("tools/curator_host/prompt.md", "tools/curator_host/grooming.md")
ASSIGNMENT_PROFILES = ("data/assignments/benchmark-profile.md", "data/assignments/authentic-campaign-profile.md")
EXECUTABLE_PROMPTS = ("docs/player-guide.md", *CURATOR_PROMPTS, *ASSIGNMENT_PROFILES)
CODE_SUFFIXES = {".py", ".mjs", ".js", ".cjs", ".json", ".mm", ".cpp", ".h", ".sh"}

AGENT = re.compile(
    r"(?<![A-Za-z0-9])(?:Codex|CODEX|(?i:Claude(?:Code|CLI)?|agy(?:CLI)?|Antigravity(?:CLI)?|CodexCLI))"
    r"(?![A-Za-z0-9])"
    r"|(?<![A-Za-z0-9])codex(?=_|-(?!like\b)[A-Za-z0-9]|\s+(?:v?\d|--?"
    r"|(?i:apply|app|app-server|cli|cloud|command|completion|debug|doctor|exec"
    r"|execpolicy|features|fork|help|login|logout|mcp|mcp-server|plugin|resume|review|sandbox|update)\b))"
    r"|(?<=_)codex(?![A-Za-z0-9])"
    r"|\b(?:npx|install)(?:[ \t]+--?[\w-]+)*[ \t]+codex(?![A-Za-z0-9])"
)
PLAYER_HOST = re.compile(
    r"(?<![A-Za-z0-9])(?:Pi(?=\d+\.\d+|[^A-Za-z0-9]|$)|PI(?=_)"
    r"|(?i:earendil|pi-player-host|pi-agent-core|pi-ai|pi-mcp)(?![A-Za-z0-9]))"
)
MODEL_TIERS = r"Opus|Terra|Sonnet|Haiku|Fable|Sol|Astra|Luna|Neon|Carbon|Argon|Flash|Llama"
PROVIDER_OR_MODEL = re.compile(
    r"(?<![A-Za-z0-9])(?:(?i:OpenRouter|Anthropic|OpenAI|DeepSeek|DeepInfra|Baseten"
    rf"|Google|Gemini|GPT|Qwen\d*|Kimi|flash_lite)|{MODEL_TIERS})(?![A-Za-z0-9])"
    rf"|(?i:(?<![A-Za-z0-9])(?:{MODEL_TIERS})(?=\s*\d|\s+(?:arm|model|tier)\b|-[A-Za-z0-9])"
    rf"|(?<=[A-Za-z0-9]-)(?:{MODEL_TIERS})(?![A-Za-z0-9]))"
)


def source_scope():
    for directory in ("harness", "tools"):
        for path in sorted((ROOT / directory).rglob("*")):
            relative = path.relative_to(ROOT).as_posix()
            if (path.suffix not in CODE_SUFFIXES or not path.is_file()
                    or relative.startswith(SOURCE_ADAPTERS)
                    or "node_modules" in path.parts or "__pycache__" in path.parts):
                continue
            source = path.read_text(encoding="utf-8")
            if path.suffix == ".md" and frontmatter.loads(source).get("status") in ("historical", "superseded"):
                continue
            yield relative, source


def source_names(line):
    text = CITATIONS.sub("", line)
    return PRODUCT.search(text) or PROVIDER.search(text)


def violations():
    found = []
    for relative, source in source_scope():
        for number, line in enumerate(source.splitlines(), 1):
            if source_names(line):
                found.append(f"{relative}:{number}: {line}")
    return found


def test_current_tooling_and_harness_code_are_host_neutral():
    assert violations() == []


def test_executable_prompts_are_host_neutral():
    # Live model instructions stay strictly host-, provider- and model-neutral.
    found = [
        f"{relative}:{number}: {line}"
        for relative in EXECUTABLE_PROMPTS
        for number, line in enumerate((ROOT / relative).read_text(encoding="utf-8").splitlines(), 1)
        if AGENT.search(line) or PROVIDER_OR_MODEL.search(line) or PLAYER_HOST.search(line)
    ]
    assert found == []


def test_the_scan_covers_code_and_executable_prompts():
    scanned = {relative for relative, _ in source_scope()}
    assert {"harness/player_tools.py", "tools/check.py"} <= scanned
    assert not any(relative.startswith(SOURCE_ADAPTERS) for relative in scanned)
    assert not any(relative.endswith(".md") for relative in scanned)
    for relative in EXECUTABLE_PROMPTS:
        assert (ROOT / relative).is_file(), relative


def test_harness_and_tools_keep_their_provider_and_model_vocabulary():
    for line in ("OPENROUTER = Provider(", "an Anthropic request", "set openai_key", "model='gpt-4o'", "the opus arm",
                 "Opus 4", "GPT-5", "the Terra arm", "Gemini Pro", "gemini-pro", "Sonnet and Haiku", "`CLAUDE.md`"):
        assert source_names(line), line
    assert not source_names("Antigravity agy DeepSeek Fable Sol Astra")
    assert not source_names("a gptq opusculum terrain terrace route geminian haikus sonnets")
    assert not source_names("[provider docs](https://openrouter.ai/docs/faq)")


def test_game_semantics_live_at_binding_boundary():
    root = Path(__file__).resolve().parents[1]
    files = [
        *(root / 'harness/evaluation/core').glob('*.py'),
        *(root / 'harness/viewer').glob('*.py'),
        *(root / 'web/app').glob('*.js'),
        *(root / 'tools/curator_host').glob('*.py'),
        root / 'tools/curator_host/prompt.md',
        root / 'tools/endurance_eval.py',
    ]
    game_terms = re.compile(
        r'\b(?:cdda|cataclysm|hunger|thirst|weariness|lethal|86400|86_400)\b'
        r'|vital\.limb\.|creatures listed|spring, day|death_cause[\x22\x27]',
        re.IGNORECASE)
    binding_contract = root / 'harness/evaluation/core/binding.py'
    assert not [(path.relative_to(root), match[0])
                for path in files for match in game_terms.finditer(path.read_text())
                if (path, match[0]) != (binding_contract, 'lethal')]
