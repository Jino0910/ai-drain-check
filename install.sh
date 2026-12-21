#!/bin/sh
# 스킬 폴더에 직접 설치한다. 다시 실행하면 최신 내용으로 덮어쓴다.
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="${CLAUDE_SKILLS_DIR:-$HOME/.claude/skills}/ai-drain-check"
rm -rf "$DEST"
mkdir -p "$DEST"
cp -R "$SRC/SKILL.md" "$SRC/references" "$SRC/scripts" "$DEST/"
find "$DEST" -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null || true
echo "설치했습니다: $DEST"
echo "Claude Code에서 /ai-drain-check 를 입력하세요. 보이지 않으면 /reload-skills 를 실행합니다."
