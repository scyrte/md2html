#!/usr/bin/env bash
# 一键校验并推送：bash sync.sh "改动说明"
# 校验内容：Python 语法、隐私闸门；然后 commit + push
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

MSG="${1:-}"
if [ -z "$MSG" ]; then
  echo "用法: bash sync.sh \"改动说明\"" >&2
  exit 1
fi

# 1. 语法检查
python3 -m py_compile md2html.py || { echo "✗ Python 语法错误，已中止" >&2; exit 1; }

# 2. 隐私闸门：只检查本次要提交的文件
changed="$(git diff --cached --name-only; git diff --name-only; git ls-files --others --exclude-standard)"
changed="$(echo "$changed" | sort -u | grep -v '^$' | grep -vE '^sync\.sh$' || true)"
if [ -n "$changed" ]; then
  leaks="$(echo "$changed" | xargs grep -l -E '/home/[a-z]+|/Users/|192\.168\.[0-9]+\.[0-9]+|(^|[^a-z])van([^a-z]|$)|deepseek-harness|工作台|\.dsh' 2>/dev/null || true)"
  if [ -n "$leaks" ]; then
    echo "✗ 疑似隐私内容，已中止：" >&2
    echo "$leaks" >&2
    exit 1
  fi
fi

if [ -z "$(git status --porcelain)" ]; then
  echo "没有改动"; exit 0
fi

git add -A
git commit -m "$MSG"
git push
echo "--- 已推送 ---"
git log --oneline -1
git -C . describe --tags --always 2>/dev/null || true
