# md2html

把 Markdown 转成**单文件 HTML**：CSS 与图表全部内联，零外部依赖，双击即可读，`Ctrl+P` 可打印或另存 PDF。

为「写给非技术读者的长文」而做：报告、方案对比、操作指引、评审记录、演示稿。

## 特性

| | |
|---|---|
| **单文件** | 一个 `.html` 带走，邮件、U 盘、飞机上都能打开 |
| **Mermaid** | 写 ` ```mermaid ` 块即出图；gzip 内联（约 1.3 MB），深浅双套，打印强制浅色 |
| **5 种版式** | `doc` / `guide` / `report` / `compare` / `deck` |
| **目录** | 宽屏侧栏悬浮（≥1400px）；窄屏抽屉（≤900px 右下角按钮） |
| **打印友好** | A4 分页控制、标题不落单、表格与代码块不跨页、颜色保真 |
| **中文排版** | 保留中文锚点、CJK 字体栈、中英混排字距 |
| **细节** | 滚动进度条、代码复制按钮、图片灯箱、GitHub Alert、脚注、表格横向滚动 |
| **可追溯** | 页脚带版本号与构建指纹，改代码指纹自动变 |

## 依赖

```sh
python3 -m pip install markdown pygments
```

纯 Python，无网络、无 Node、无外部资源。

Mermaid 渲染需要一个静态资产（约 3.4 MB），**不随仓库分发**，按下面一步下载。

## 安装

```sh
git clone <this-repo> md2html
cd md2html

# 1. 安装命令与主题
bash install.sh

# 2. 下载 mermaid 资产（只需一次）
mkdir -p ~/.config/md2html
curl -L https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js \
  -o ~/.config/md2html/mermaid.min.js
```

`install.sh` 会把命令装到 `~/.local/bin/md2html`，主题放到 `~/.config/md2html/themes/`。

## 用法

```sh
md2html 报告.md                          # 生成 报告.html
md2html 报告.md --type report --meta "作者 · 日期 · 版本"
md2html 报告.md -o docs/报告.html
```

| 选项 | 说明 |
|---|---|
| `--type` | `doc` / `guide` / `report` / `compare` / `deck` |
| `--meta` | 标题下的元信息行 |
| `--toc` | `side`（侧栏，默认）/ `top`（正文顶部） |
| `--theme` | `github`（默认）/ `custom`（轻量样式） |
| `--mermaid` | `inline`（默认，约 1.3 MB）/ `raw`（3.5 MB 原文内联）/ `off`（当普通代码块） |
| `--title` / `--kicker` | 覆盖标题 / 眉题 |

### Mermaid 写法建议

状态图用英文 id + 中文标签，避免中文状态名导致布局挤压：

```mermaid
stateDiagram-v2
  state "未装" as NotInstalled
  state "已装" as Installed
  NotInstalled --> Installed: 下发资产
```

单图渲染失败只在页面内提示并保留源码，不影响整份文档。

## 演示

```sh
md2html examples/demo.md --type report
```

`examples/demo.md` 含 6 张图（流程图、时序图、状态图、类图）、Alert、表格与代码块。

## 第三方组件

本工具会把以下 MIT 组件内联进生成的 HTML，产物 `<!-- -->` 注释中保留署名：

| 组件 | 许可 | 来源 |
|---|---|---|
| mermaid | MIT | https://github.com/mermaid-js/mermaid |
| github-markdown-css | MIT | https://github.com/sindresorhus/github-markdown-css |

运行时不分发 Python 依赖（`markdown` BSD-3-Clause、`pygments` BSD-2-Clause），由使用者自行安装。

## License

MIT
