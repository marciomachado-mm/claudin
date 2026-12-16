"""Regras do validador. Toda regra cita o snapshot e o trecho que a sustentam.

Listas de campos aceitos (SKILL_FIELDS, AGENT_FIELDS, RULE_FIELDS) espelham a tabela
"Frontmatter fields by file" de `claude-directory.md`; um teste compara as duas, então
um campo novo na doc quebra o teste em vez de virar falso positivo em silêncio.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Iterator
from pathlib import Path

from .core import MarkdownFile, Target, rule

SKILL_FIELDS = frozenset({
    "name", "description", "when_to_use", "argument-hint", "arguments",
    "disable-model-invocation", "user-invocable", "allowed-tools", "disallowed-tools",
    "model", "effort", "context", "agent", "background", "hooks", "paths", "shell",
    "metadata", "license", "compatibility",
})
AGENT_FIELDS = frozenset({
    "name", "description", "tools", "disallowedTools", "model", "permissionMode",
    "maxTurns", "autoCompactWindow", "skills", "mcpServers", "hooks", "memory",
    "background", "effort", "isolation", "color", "initialPrompt", "omitClaudeMd",
    "experimental",
})
RULE_FIELDS = frozenset({"paths"})

PLUGIN_IGNORED_AGENT_FIELDS = ("hooks", "mcpServers", "permissionMode")
FILE_PATH_TOOLS = {
    "Write": "Edit", "NotebookEdit": "Edit", "MultiEdit": "Edit", "Glob": "Read", "Grep": "Read",
}
CONTENT_FIELDS = {
    "Bash": "command", "PowerShell": "command", "Read": "file_path", "Edit": "file_path",
    "Write": "file_path", "Grep": "path", "Glob": "path", "NotebookEdit": "notebook_path",
    "WebFetch": "url",
}
RULE_RE = re.compile(r"^(?P<tool>[A-Za-z_][\w]*)\((?P<spec>.*)\)$")
SKILL_DESCRIPTION_LIMIT = 1536
AGENT_NAME_LIMIT = 256
AUTO_COMPACT_MIN = 100_000
ON_DEMAND_CHAR_LIMIT = 40_000


def _parsed(files: list[MarkdownFile]) -> Iterator[MarkdownFile]:
    return (f for f in files if f.error is None and f.fm.present)


def _manifest_skill_paths(t: Target) -> list[Path]:
    """Pastas da chave `skills` do plugin.json, que somam à `skills/` (plugins-reference.md).

    Um plugin que agrupa skills por categoria lista `./skills/<categoria>/<nome>`: a pasta
    da categoria não tem SKILL.md e não precisa ter.
    """
    if not t.is_plugin:
        return []
    try:
        manifest = json.loads((t.root / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return []
    entries = manifest.get("skills") if isinstance(manifest, dict) else None
    if isinstance(entries, str):
        entries = [entries]
    if not isinstance(entries, list):
        return []
    return [(t.root / e).resolve() for e in entries if isinstance(e, str)]


def _bad_name_chars(name: str) -> list[str]:
    """Motivos pelos quais o Claude Code recusa um nome de skill ou comando."""
    reasons: list[str] = []
    if "<" in name or ">" in name:
        reasons.append("contém < ou >")
    if name != name.strip() or "  " in name:
        reasons.append("espaço no início, no fim ou duplicado")
    for ch in name:
        category = unicodedata.category(ch)
        if ch == "​" or category == "Cf":
            reasons.append(f"caractere invisível ou de direção U+{ord(ch):04X}")
        elif category == "Cc":
            reasons.append(f"caractere de controle U+{ord(ch):04X}")
        elif category in ("Co", "Cn"):
            reasons.append(f"caractere de uso privado ou não atribuído U+{ord(ch):04X}")
        elif category == "Zs" and ch != " ":
            reasons.append(f"espaço especial U+{ord(ch):04X}")
    return sorted(set(reasons))


# --- Frontmatter -------------------------------------------------------------------


@rule(
    "FM-001", severity="error",
    title="Frontmatter faz parse",
    source="claude-directory.md",
    evidence="read their configuration from YAML",
)
def frontmatter_parses(t: Target) -> Iterator[tuple[Path, str]]:
    for f in [*t.skills, *t.agents, *t.rules]:
        if f.error:
            yield f.path, f"frontmatter inválido: {f.error}"


# --- Skills ------------------------------------------------------------------------


@rule(
    "SKILL-001", severity="error",
    title="Pasta de skill tem SKILL.md",
    source="skills.md",
    evidence="Create a `SKILL.md` file with instructions",
)
def skill_has_file(t: Target) -> Iterator[tuple[Path, str]]:
    if _manifest_skill_paths(t):
        return  # o manifesto escolhe as pastas: a pasta de fora pode ser de propósito (SKILL-006)
    for d in t.skill_dirs:
        if not (d / "SKILL.md").is_file():
            yield d, "pasta de skill sem SKILL.md: a skill não é descoberta"


@rule(
    "SKILL-006", severity="warn",
    title="Pasta fora da chave skills do plugin.json não carrega",
    source="plugins-reference.md",
    evidence="The `skills/` directory is still scanned, and the listed directories load alongside it",
)
def skill_dir_outside_manifest(t: Target) -> Iterator[tuple[Path, str]]:
    # Com a chave `skills`, deixar uma pasta de fora costuma ser escolha (rascunho, coleção
    # não publicada); sem ela, a pasta vazia é quase sempre engano, e quem acusa é a SKILL-001.
    declared = _manifest_skill_paths(t)
    if not declared:
        return
    for d in t.skill_dirs:
        if (d / "SKILL.md").is_file() or any(d in p.parents or d == p for p in declared):
            continue
        yield d, ("pasta sem SKILL.md e fora da chave skills do plugin.json: as skills dela não carregam. "
                  "Se é de propósito (rascunho, coleção não publicada), tudo bem; se não, liste a pasta no manifesto")


@rule(
    "SKILL-002", severity="warn",
    title="Skill tem description",
    source="skills.md",
    evidence="If omitted, uses the first non-empty line of the markdown content",
)
def skill_has_description(t: Target) -> Iterator[tuple[Path, str]]:
    for f in t.skills:
        if f.error is None and not f.fm.text("description"):
            yield f.path, "sem description: o Claude usa a primeira linha do corpo para decidir quando chamar a skill"


@rule(
    "SKILL-003", severity="warn",
    title="description + when_to_use cabem na listagem",
    source="skills.md",
    evidence="is truncated at 1,536 characters in the skill listing",
)
def skill_description_length(t: Target) -> Iterator[tuple[Path, str]]:
    for f in _parsed(t.skills):
        size = len(f.fm.text("description") or "") + len(f.fm.text("when_to_use") or "")
        if size > SKILL_DESCRIPTION_LIMIT:
            yield f.path, f"description + when_to_use com {size} caracteres: o que passar de {SKILL_DESCRIPTION_LIMIT} é cortado"


@rule(
    "SKILL-004", severity="error",
    title="Nome de skill sem caracteres recusados",
    source="skills.md",
    evidence="Claude Code refuses a command name or a frontmatter `name` that contains characters such as these",
)
def skill_name_chars(t: Target) -> Iterator[tuple[Path, str]]:
    if not t.is_plugin:  # em plugin, a pasta tem os caracteres trocados por hífen
        for d in t.skill_dirs:
            if reasons := _bad_name_chars(d.name):
                yield d, f"nome da pasta recusado ({'; '.join(reasons)}): a skill não carrega"
    for f in _parsed(t.skills):
        name = f.fm.text("name")
        if name and (reasons := _bad_name_chars(name)):
            yield f.path, f"name recusado ({'; '.join(reasons)}): não aparece no menu / nem invoca"


@rule(
    "SKILL-005", severity="warn",
    title="Skill só usa campos de frontmatter conhecidos",
    source="claude-directory.md",
    evidence="`name`, `description`, `when_to_use`, `argument-hint`",
)
def skill_unknown_fields(t: Target) -> Iterator[tuple[Path, str]]:
    for f in _parsed(t.skills):
        if unknown := sorted(set(f.fm.fields) - SKILL_FIELDS):
            yield f.path, f"campo(s) desconhecido(s): {', '.join(unknown)}"


# --- Agentes -----------------------------------------------------------------------


@rule(
    "AGENT-001", severity="error",
    title="Agente tem name e description",
    source="sub-agents.md",
    evidence="| `description` | Yes | When Claude should delegate to this subagent |",
)
def agent_required(t: Target) -> Iterator[tuple[Path, str]]:
    for f in t.agents:
        if f.error:
            continue
        missing = [k for k in ("name", "description") if not f.fm.text(k)]
        if missing:
            yield f.path, f"campo(s) obrigatório(s) ausente(s): {', '.join(missing)}"


@rule(
    "AGENT-002", severity="error",
    title="Nome de agente válido",
    source="sub-agents.md",
    evidence="Unique identifier of at most 256 characters",
)
def agent_name(t: Target) -> Iterator[tuple[Path, str]]:
    for f in _parsed(t.agents):
        name = f.fm.text("name") or ""
        if ":" in name:
            yield f.path, f"name '{name}' tem ':', reservado para identificadores de plugin"
        if len(name) > AGENT_NAME_LIMIT:
            yield f.path, f"name com {len(name)} caracteres (máximo {AGENT_NAME_LIMIT})"


@rule(
    "AGENT-003", severity="warn",
    title="Agente só usa campos de frontmatter conhecidos",
    source="sub-agents.md",
    evidence="Claude Code ignores a field it doesn't recognize without reporting an error",
)
def agent_unknown_fields(t: Target) -> Iterator[tuple[Path, str]]:
    for f in _parsed(t.agents):
        if unknown := sorted(set(f.fm.fields) - AGENT_FIELDS):
            yield f.path, f"campo(s) ignorado(s) em silêncio: {', '.join(unknown)} (camelCase exato)"


@rule(
    "AGENT-004", severity="error",
    title="autoCompactWindow é inteiro a partir do mínimo",
    source="sub-agents.md",
    evidence="a token count of `100000` or more",
    since="2.1.296",
)
def agent_auto_compact(t: Target) -> Iterator[tuple[Path, str]]:
    for f in _parsed(t.agents):
        value = f.fm.text("autoCompactWindow")
        if value is None:
            continue
        if not value.isdigit() or int(value) < AUTO_COMPACT_MIN:
            yield f.path, f"autoCompactWindow '{value}' é ignorado: use inteiro puro a partir de {AUTO_COMPACT_MIN} (sem sufixo como 200k)"


@rule(
    "AGENT-005", severity="warn",
    title="disallowedTools com especificador remove a tool inteira",
    source="sub-agents.md",
    evidence="still removes the whole tool from the subagent",
)
def agent_disallowed_specifier(t: Target) -> Iterator[tuple[Path, str]]:
    for f in _parsed(t.agents):
        for entry in f.fm.items("disallowedTools"):
            if "(" in entry and not entry.startswith("mcp__"):
                yield f.path, f"'{entry}' tira a tool inteira do agente; para bloquear só o comando, use permissions.deny"


@rule(
    "AGENT-006", severity="warn",
    title="tools sem especificador de comando",
    source="sub-agents.md",
    evidence="The `tools` and `disallowedTools` fields also take entries for a whole MCP server",
)
def agent_tools_specifier(t: Target) -> Iterator[tuple[Path, str]]:
    for f in _parsed(t.agents):
        for entry in f.fm.items("tools"):
            if "(" in entry and not entry.startswith(("Agent(", "mcp__")):
                yield f.path, f"'{entry}' não é nome de tool: tools aceita nomes exatos, mcp__servidor e Agent(tipo); restrição por comando vai em permissions"


@rule(
    "AGENT-007", severity="warn",
    title="Agente de plugin não depende de campos ignorados",
    source="sub-agents.md",
    evidence="plugin subagents don't support the `hooks`, `mcpServers`, or `permissionMode` frontmatter fields",
)
def agent_plugin_ignored(t: Target) -> Iterator[tuple[Path, str]]:
    if not t.is_plugin:
        return
    for f in _parsed(t.agents):
        if used := [k for k in PLUGIN_IGNORED_AGENT_FIELDS if k in f.fm.fields]:
            yield f.path, f"{', '.join(used)} é ignorado em agente de plugin"


# --- Rules -------------------------------------------------------------------------


@rule(
    "RULE-001", severity="warn",
    title="Rule só usa o campo paths",
    source="claude-directory.md",
    evidence="`rules/*.md` | `paths`",
)
def rule_fields(t: Target) -> Iterator[tuple[Path, str]]:
    for f in _parsed(t.rules):
        if unknown := sorted(set(f.fm.fields) - RULE_FIELDS):
            yield f.path, f"campo(s) sem efeito em rule: {', '.join(unknown)}"


@rule(
    "INSTR-001", severity="warn",
    title="Instrução sob demanda cabe no limite de tamanho",
    source="memory.md",
    evidence="is over a per-file size limit, Claude receives only the start of it",
    since="2.1.309",
)
def instruction_size(t: Target) -> Iterator[tuple[Path, str]]:
    # 40.000 caracteres é o limite da janela de 200K, o menor; com janela de 1M é maior.
    limit = ON_DEMAND_CHAR_LIMIT
    files = list(t.subdir_instruction_files)
    files += [f.path for f in _parsed(t.rules) if "paths" in f.fm.fields]
    for path in files:
        size = len(path.read_text(encoding="utf-8", errors="replace"))
        if size > limit:
            yield path, (f"{size} caracteres: acima de {limit} o Claude recebe só o começo (janela de 200K) "
                         "e o resto só se ler o arquivo; divida em rules menores")


CODE_RE = re.compile(r"```.*?```|~~~.*?~~~|`[^`\n]*`", re.S)


def _imports(path: Path, target: str) -> bool:
    """O arquivo importa `target` com `@` fora de código (memory.md: imports em code span não valem)."""
    text = CODE_RE.sub("", path.read_text(encoding="utf-8", errors="replace"))
    return re.search(rf"(?<![\w@])@(?:\./)?{re.escape(target)}(?![\w.-])", text) is not None


@rule(
    "INSTR-002", severity="warn",
    title="AGENTS.md não fica esquecido ao lado de um CLAUDE.md",
    source="memory.md",
    evidence="| An `AGENTS.md` and a `CLAUDE.md` or `CLAUDE.local.md` in your working directory or above it | Your `CLAUDE.md` files only |",
    since="2.1.277",
)
def agents_md_shadowed(t: Target) -> Iterator[tuple[Path, str]]:
    if t.is_plugin:
        return
    agents = t.root / "AGENTS.md"
    if not agents.is_file():
        return
    claude_files = [p for p in (t.root / "CLAUDE.md", t.root / ".claude" / "CLAUDE.md", t.root / "CLAUDE.local.md") if p.is_file()]
    if not claude_files:
        return
    # Link simbólico para o AGENTS.md conta como import (memory.md, "imports or symlinks to")
    if any(p.resolve() == agents.resolve() or _imports(p, "AGENTS.md") for p in claude_files):
        return
    names = ", ".join(p.relative_to(t.root).as_posix() for p in claude_files)
    yield agents, (f"com {names} no projeto, o Claude não lê este AGENTS.md (padrão claude-md-or-agents-md): "
                   "importe-o com uma linha `@AGENTS.md` no CLAUDE.md, ou mude Project instructions no /config")


# --- Settings e permissões ---------------------------------------------------------


@rule(
    "SET-001", severity="error",
    title="settings é JSON estrito",
    source="settings.md",
    evidence="Settings files are strict JSON",
)
def settings_json(t: Target) -> Iterator[tuple[Path, str]]:
    for path in t.settings_files:
        if path not in t.settings:
            yield path, "JSON inválido (comentário ou vírgula sobrando?): o Claude Code ignora o arquivo"


@rule(
    "PERM-001", severity="error",
    title="Regra de caminho usa Edit ou Read",
    source="permissions.md",
    evidence="It accepts a rule with a path other than `*` for one of the tools below but doesn't match a read, search, or edit against it.",
    since="2.1.210",
)
def perm_file_tools(t: Target) -> Iterator[tuple[Path, str]]:
    for path, kind, entry in t.permission_rules():
        m = RULE_RE.match(entry)
        if m and m.group("tool") in FILE_PATH_TOOLS and m.group("spec").strip() not in ("", "*"):
            use = FILE_PATH_TOOLS[m.group("tool")]
            yield path, f"{kind}: '{entry}' nunca é consultada; use {use}({m.group('spec')})"


@rule(
    "PERM-002", severity="error",
    title="Regra não casa o campo principal da tool",
    source="permissions.md",
    evidence="You can't match a tool's primary content field this way",
)
def perm_content_field(t: Target) -> Iterator[tuple[Path, str]]:
    for path, kind, entry in t.permission_rules():
        m = RULE_RE.match(entry)
        if not m:
            continue
        field_name = CONTENT_FIELDS.get(m.group("tool"))
        if field_name and m.group("spec").startswith(f"{field_name}:"):
            yield path, f"{kind}: '{entry}' é ignorada (campo principal '{field_name}' não se casa assim)"


@rule(
    "PERM-004", severity="info",
    title="Deny de arquivo com ./ só cobre a raiz",
    source="permissions.md",
    evidence="Bare filenames follow gitignore semantics and match at any depth",
)
def perm_dot_slash_filename(t: Target) -> Iterator[tuple[Path, str]]:
    for path, kind, entry in t.permission_rules():
        m = RULE_RE.match(entry)
        if not (m and kind in ("deny", "ask") and m.group("tool") in ("Read", "Edit")):
            continue
        spec = m.group("spec").strip()
        name = spec[2:]
        # Só nome de arquivo simples: './.env' sim; './src/**' e './secrets/' não.
        if spec.startswith("./") and name and "/" not in name and "*" not in name:
            yield path, (f"{kind}: '{entry}' casa só na raiz do projeto; se a intenção é cobrir "
                         f"qualquer pasta (monorepo), use {m.group('tool')}({name})")


@rule(
    "PERM-003", severity="info",
    title="deny de Bash por argumento é frágil",
    source="permissions.md",
    evidence="Bash permission patterns that try to constrain command arguments are fragile",
)
def perm_bash_args(t: Target) -> Iterator[tuple[Path, str]]:
    for path, kind, entry in t.permission_rules():
        m = RULE_RE.match(entry)
        spec = m.group("spec").strip() if m else ""
        # Uma regra 'command:' já é ignorada pelo Claude Code e reportada pelo PERM-002.
        if kind == "deny" and m and m.group("tool") == "Bash" and " " in spec and not spec.startswith("command:"):
            yield path, f"deny '{entry}' é contornável por variações do comando; para isolamento real, use o sandbox (macOS, Linux ou WSL2)"
