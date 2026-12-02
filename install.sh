#!/usr/bin/env bash
# md2html 全局安装：命令进 PATH + 主题进配置目录（幂等，可重复执行）
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="${HOME}/.local/bin"
CFG="${HOME}/.config/md2html"
VERSION="$(python3 "$SRC/md2html.py" --version | awk '{print $2}')"

# 依赖检查（缺了提示但不中断）
python3 -c "import markdown, pygments" 2>/dev/null || \
  echo "警告：缺 python 依赖，请先运行：python3 -m pip install markdown pygments"

mkdir -p "$BIN" "$CFG/themes"
install -m 755 "$SRC/md2html.py" "$BIN/md2html"
cp -f "$SRC"/themes/*.css "$CFG/themes/"

echo "已安装 md2html ${VERSION} -> ${BIN}/md2html"
echo "主题目录 -> ${CFG}/themes"
echo "自检："
"$BIN/md2html" --version

case ":${PATH}:" in
  *":${BIN}:"*)
    echo "PATH 已包含 ${BIN}，可直接用 md2html"
    ;;
  *)
    echo "提示：把下面一行加到 ~/.bashrc 后重开终端："
    echo '  export PATH="$HOME/.local/bin:$PATH"'
    ;;
esac
