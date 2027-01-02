"""
Dynamic ICM-style Markdown Skill Contract Loader for Casa-poki agent-hub.

Loads live `.agents/skills/<skill>/SKILL.md` contracts on demand per specialist,
strips YAML frontmatter, enforces a strict per-agent character budget for token
discipline, and hot-reloads automatically whenever a file's mtime changes.
"""

import logging
import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger("skill_loader")

MAX_SKILL_CONTRACT_CHARS = int(os.environ.get("MAX_SKILL_CONTRACT_CHARS", "9000"))

SPECIALIST_SKILL_MAP: Dict[str, List[str]] = {
    "it": ["casa-poki-ops", "all-agent-quorum"],
    "auditor": ["dream-loop", "social-critic-antislop", "all-agent-quorum"],
    "trainer": ["dream-loop", "all-agent-quorum"],
    "intake": ["all-agent-quorum"],
    "finance": ["fiona-financial-controller", "all-agent-quorum"],
    "marketing": ["loki-social-media-team", "loki-social-doctrine", "all-agent-quorum"],
    "cma": ["all-agent-quorum"],
    "homeassistant": ["all-agent-quorum"],
    "tax_auditor": ["fiona-financial-controller", "all-agent-quorum"],
    "social_scout": ["wa-real-estate-market-intel", "all-agent-quorum"],
    "avatar_artist": ["loki-avatar-studio", "all-agent-quorum"],
    "content_producer": ["loki-social-doctrine", "loki-brand-design", "all-agent-quorum"],
    "social_ops": ["social-analytics-cadence", "loki-social-media-team", "all-agent-quorum"],
    "seo_strategist": ["all-agent-quorum", "loki-seo-team", "seo-audit", "seo-geo", "schema", "web-perf"],
    "gbp_local": ["all-agent-quorum", "loki-seo-team", "seo-local", "seo-audit"],
    "innovation_scout": ["innovation-scout", "all-agent-quorum", "loki-brand-design", "loki-social-doctrine", "loki-seo-team"],
}

# Cache keyed by resolved file path -> (mtime_ns, cleaned_markdown)
_SKILL_CACHE: Dict[str, Tuple[int, str]] = {}

_FRONTMATTER_RE = re.compile(r"\A---\s*\r?\n.*?\r?\n---\s*(?:\r?\n|$)", re.DOTALL)


def resolve_skills_dir(explicit_dir: Optional[str] = None) -> Path:
    """
    Resolves the `.agents/skills` directory across container and host environments:
      1. explicit_dir argument (for tests/overrides)
      2. AGENT_SKILLS_DIR environment variable
      3. /workspace/.agents/skills (agent-hub Docker bind mount)
      4. <repo>/.agents/skills (host / local unit tests)
    """
    if explicit_dir:
        return Path(explicit_dir)

    env_dir = os.environ.get("AGENT_SKILLS_DIR")
    if env_dir:
        return Path(env_dir)

    container_dir = Path("/workspace/.agents/skills")
    if container_dir.is_dir():
        return container_dir

    return Path(__file__).resolve().parent.parent / ".agents" / "skills"


def strip_yaml_frontmatter(text: str) -> str:
    """Removes leading YAML frontmatter (`--- ... ---`) from a SKILL.md document."""
    return _FRONTMATTER_RE.sub("", text, count=1).strip()


def _resolve_extra_skill_dirs() -> List[Path]:
    candidates = [
        Path("/root/.gemini/config/plugins/marketing-skills/skills"),
        Path("/root/.gemini/config/plugins/cloudflare/skills"),
        Path("/home/lokesh/.gemini/config/plugins/marketing-skills/skills"),
        Path("/home/lokesh/.gemini/config/plugins/cloudflare/skills"),
    ]
    return [p for p in candidates if p.is_dir()]


def _read_skill_file(skill_name: str, skills_dir: Path) -> Optional[str]:
    """Reads a single SKILL.md with mtime-based hot-reload caching."""
    # Reject path traversal characters
    if not skill_name or "/" in skill_name or "\\" in skill_name or ".." in skill_name:
        logger.warning("Ignoring invalid skill name: %r", skill_name)
        return None

    skill_path = skills_dir / skill_name / "SKILL.md"
    if not skill_path.is_file():
        for extra_dir in _resolve_extra_skill_dirs():
            alt = extra_dir / skill_name / "SKILL.md"
            if alt.is_file():
                skill_path = alt
                break
    try:
        stat = skill_path.stat()
    except OSError:
        logger.warning("Skill contract not found for %r at %s", skill_name, skill_path)
        return None

    cache_key = str(skill_path.resolve())
    cached = _SKILL_CACHE.get(cache_key)
    if cached and cached[0] == stat.st_mtime_ns:
        return cached[1]

    try:
        raw = skill_path.read_text(encoding="utf-8")
    except OSError as exc:
        logger.warning("Failed reading skill contract %s: %s", skill_path, exc)
        return None

    cleaned = strip_yaml_frontmatter(raw)
    _SKILL_CACHE[cache_key] = (stat.st_mtime_ns, cleaned)
    return cleaned


def clear_skill_cache() -> None:
    """Clears the in-memory mtime cache (primarily for tests)."""
    _SKILL_CACHE.clear()


def load_specialist_skills(
    agent_id: str,
    skills_dir: Optional[str] = None,
    max_chars: int = MAX_SKILL_CONTRACT_CHARS,
) -> Tuple[str, List[str]]:
    """
    Loads all mapped live SKILL.md contracts for `agent_id`.

    Returns:
        (formatted_prompt_block, loaded_skill_names)
        Returns ("", []) if the specialist has no mapped skills or none are readable.
    """
    skill_names = SPECIALIST_SKILL_MAP.get(agent_id, [])
    if not skill_names:
        return "", []

    base_dir = resolve_skills_dir(skills_dir)
    sections: List[str] = []
    loaded: List[str] = []

    per_skill_cap = max(1800, max_chars // max(1, len(skill_names))) if max_chars > 0 and len(skill_names) > 1 else 0
    for idx, name in enumerate(skill_names):
        body = _read_skill_file(name, base_dir)
        if not body:
            continue
        if per_skill_cap and idx > 0 and len(body) > per_skill_cap:
            body = body[:per_skill_cap].rstrip() + "\n[...]"
        sections.append(f"### Skill Contract: `{name}`\n{body}")
        loaded.append(name)

    if not sections:
        return "", []

    combined = "\n\n".join(sections)
    if max_chars > 0 and len(combined) > max_chars:
        suffix = "\n\n[Skill contract truncated to preserve token budget]"
        cutoff = max(0, max_chars - len(suffix))
        combined = combined[:cutoff].rstrip() + suffix

    return combined, loaded
