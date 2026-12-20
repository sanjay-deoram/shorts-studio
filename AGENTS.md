# Shorts Studio

For standard videos and thumbnails, read and follow the [editing guide](.agents/standard-edit.md).
Run tools from the repository root with `.venv/bin/python`.

Use a special video format only when requested. Follow its skill and keep its
renderer and configuration separate from the standard edit.

- [half-split](.agents/skills/half-split/SKILL.md) puts the screen recording above the camera and captions at the seam.
- [split-screen](.agents/skills/split-screen/SKILL.md) creates a screen recording card with a separate face panel.

For frontend design, audits, and polish, use [impeccable](.agents/skills/impeccable/SKILL.md) when installed.

Maintain shared instructions and skills in `.agents/`. The `.claude/skills`
link exposes the same skills to Claude Code. If your client doesn't list a
skill, open its `SKILL.md` directly. Resolve bundled scripts and references
relative to the skill directory. A slash command is optional.
