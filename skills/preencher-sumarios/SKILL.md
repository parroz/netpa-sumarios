---
name: preencher-sumarios
description: Drafts, posts and checks the class summaries (sumários) in netPA, Universidade Lusófona's academic system, for the class this project belongs to. Use when the user wants to fill in or post summaries ("preenche os sumários", "lança os sumários", "fill the summaries", "post this week's summaries"), asks which summaries are missing or past the deadline ("que sumários faltam?"), or wants to see what was already posted ("que sumários já lancei?", "mostra os sumários lançados", "show the posted summaries").
---

# Preencher sumários no netPA

Post the lesson summaries for this class to netPA, or show what's already there. The netPA work is done by a bundled script; your job is to find which lessons are open, draft good summaries from this project's materials, get the user's approval, and post.

If the user only wants to know what's posted or missing, do steps 1 and 2 and stop: see "Checking what's posted".

Everything this skill needs ships in its own folder, the one that contains this `SKILL.md`: `scripts/sumarios.py`, `assets/` (templates for the user) and `references/` (your notes). Paths below are relative to that folder.

Run the script from the project folder, so it finds the user's `netpa.toml` there, calling it by its absolute path: `python3 <skill folder>/scripts/sumarios.py`. Write the real path into each command; don't rely on a shell variable from an earlier command.

## Hard rules

- **Never post without explicit approval in chat** of the exact text shown. Run with `--simular` first; run with `--confirmar` only after the user says yes to that plan. Edits mean a new `--simular` and a new yes.
- **Never read, print, cat or quote `netpa.toml`**: it holds the user's password. Only check that it exists (`ls`). Never put the password on a command line.
- Lessons in state **Faltou** are past the deadline and read-only on the web. Do not try to post them. Tell the user to post them late from the Lusófona mobile app, which asks for a justification. Offer to draft the Summary/Description text for them to paste there.

## Workflow

### 1. Check setup

Look for `netpa.toml` in the project folder (or a parent). If it's missing, stop and explain the one-time setup: copy `assets/netpa.exemplo.toml` into the project folder as `netpa.toml` and fill in `user`, `ano_letivo` and, optionally, `uc` for this class. You may write these yourself if the user tells you their netPA user and the UC; never write the password. If the project is a git repo and `netpa.toml` isn't ignored, add it to `.gitignore`.

The password:
- **On the user's Mac** (any local agent): leave `password` out of `netpa.toml`; the script reads it from the macOS Keychain (service `netpa`). If the Keychain has no entry, the script fails at login. Ask the user to run `security add-generic-password -s netpa -a <user> -w` in their own terminal.
- **Cowork (sandbox, no Keychain):** the user writes `password = "..."` into `netpa.toml` themselves; never take it in chat.

### 2. List what's open

```bash
python3 <skill folder>/scripts/sumarios.py listar
```

Each line is `date weekday time  UC (code) / turma  state`. "Por Lançar" lessons can be posted. If there is nothing "Por Lançar", say so (and mention any "Faltou") and stop.

Turma prefixes: `T…` = theory (Teórica), `L…` = lab (Laboratorial), `P…` = practical (Prática). Usually all turmas of the same kind in one week get the same summary: confirm this from the list rather than assuming (e.g. two theory lessons for the same turma in one week need different texts and a `datas` filter).

### 3. Draft the summaries from the class materials

For each open week and each kind of lesson, work out what was taught on that date:

- Search this project for that week's materials: the semester plan / calendar (often lists lesson number → date → topic), slide decks, worksheets (fichas), quizzes. Match by date, week number or lesson number.
- Look at what was already posted for earlier weeks: the previous `sumarios/*.toml` week files in this project, to continue the numbering and keep the style consistent. `listar --todos` shows which lessons are already posted, with their titles.
- If the materials don't make it clear which content went with that date, ask the user: don't guess.

Style: if the project has `sumarios/estilo.md` (the teacher's own examples, rules and notes about their turmas), follow it: it overrides the defaults. Otherwise follow `references/estilo.md`, and once a few weeks are posted, offer to create `sumarios/estilo.md` from `assets/estilo.exemplo.md`.

Write in European Portuguese:
- **resumo**: short title, max 100 characters.
- **texto**: 2–6 lines, one topic per line; each line becomes a paragraph. Plain text, no bold, no markdown.

### 4. Write the week file

Save it in the project as `sumarios/<monday-date>.toml` (create the folder if needed); it's the record of what was posted. Format:

```toml
de = "2026-09-28"          # Monday of the week
# ate = "2026-10-04"       # optional, default de + 6 days

[[sumario]]
turmas = ["T*"]
tipo = "Teórica"           # Teórica | Teórico-prática | Prática | Seminário | Laboratorial
resumo = "Tema A - parte 2"
texto = """
Primeiro tópico da aula
Segundo tópico da aula
"""

[[sumario]]
turmas = ["L*"]
tipo = "Laboratorial"
resumo = "Tema A - exercícios"
texto = """
Exercícios sobre o tema A
"""
```

Optional per block: `presencas = 18` (default = number enrolled, which is what the user normally posts). If the script reports `nº de presenças inválido ('0')`, netPA has nobody enrolled in that turma (it happens with some turmas; note it in `sumarios/estilo.md` so you ask up front next time). Ask the user how many students attended, then add `presencas` to that turma's block. Give it its own block if the other turmas should keep the default, `datas = ["2026-09-29"]`, `uc = <código>`, `bibliografia`, `observacoes`, `link`.

### 5. Simulate and get approval

```bash
python3 <skill folder>/scripts/sumarios.py lancar sumarios/2026-09-28.toml --simular
```

Show the user, compactly: each lesson that will be posted (date, turma), and the full resumo + texto for each block. Mention lessons that are open but have no summary in the file, and any Faltou. Ask for a yes or for edits.

### 6. Post

Only after an explicit yes:

```bash
python3 <skill folder>/scripts/sumarios.py lancar sumarios/2026-09-28.toml --confirmar
```

The script re-reads netPA after posting and prints `✓`/`✗` per lesson. Report that result as-is. If any `✗`, tell the user to check those lessons in netPA in the browser; do not retry blindly.

## Checking what's posted

```bash
python3 <skill folder>/scripts/sumarios.py listar --todos
```

Lists every lesson of the year, posted ones included. Under each posted lesson, an indented line shows the title (resumo) posted in netPA. Summarise it for the user (by week, or by turma kind) rather than pasting the raw list, and point out lessons still "Por Lançar" or "Faltou".

The script doesn't fetch the full description (texto) from netPA. If the user asks for it, look in this project's `sumarios/*.toml` week files, which hold the full text of everything posted through this skill. Lessons posted another way (netPA web, mobile app) only show their title; say so and point the user to netPA.

## Errors

See `references/problemas.md` for login failures, network errors, and netPA changes.
