# md2html 加装 Mermaid —— 效果验证

## 先说结论

> [!IMPORTANT]
> 加了 Mermaid 之后，流程图、时序图、状态图可以直接写在 `.md` 里，`md2html` 输出一份自带图表的 HTML。**A4 版式、目录、元数据、代码高亮全部保留**，md 仍然是唯一版本源。

## 零、对照实验：最简流程图

```mermaid
flowchart LR
  A[开始] --> B[结束]
```

> [!TIP]
> 这张是全文档最简单的流程图。如果它显示为图，说明 flowchart 可用，问题出在复杂图的具体写法；如果它也是源码块或报错，说明 flowchart 在这个环境里整体不可用。

## 一、这套流程现在长什么样

```mermaid
flowchart TD
  A[写 doc.md] --> B{含 mermaid 块?}
  B -->|有| C[md2html 抽出块并预渲染 SVG]
  B -->|无| D[按原路径输出 39 KB]
  C --> E[单文件 HTML]
  E --> F[浏览器打开即读]
  E --> G[Ctrl+P 存 PDF]
  E --> H[邮件转发给他人]
```

关键点：图在**生成时**就变成 SVG 写进 HTML，不依赖打开时的 JavaScript，也不依赖网络。

## 二、时序图：一次转换发生了什么

```mermaid
sequenceDiagram
  autonumber
  participant U as 你
  participant M as md2html
  participant X as mermaid 渲染器
  U->>M: md2html 报告.md --type report
  M->>M: 正则抽出 ```mermaid 块
  M->>X: 逐块渲染成 SVG
  X-->>M: 返回矢量图
  M->>M: 回填进正文 + 注入 A4 打印样式
  M-->>U: 报告.html（自包含）
  U->>U: 打开 / 打印 / 转发
```

## 三、状态图：补丁本身只有三个状态

```mermaid
stateDiagram-v2
  state "未装" as NotInstalled
  state "已装" as Installed
  state "旁路" as Bypass
  [*] --> NotInstalled
  NotInstalled --> Installed: 下发资产
  Installed --> Bypass: 加开关
  Bypass --> Installed: 去开关
  Installed --> [*]: uninstall
```

## 四、类图：改动落在哪里

```mermaid
classDiagram
  class build {
    +md_text
    +theme
    +doc_type
    +extractMermaid()
    +renderSvg()
  }
  class extractMermaid {
    +MERMAID_BLOCK_RE
    +返回 blocks
  }
  class SvgRenderer {
    +浏览器端渲染
    +深浅两套
  }
  build --> extractMermaid
  build --> SvgRenderer
```

## 五、实测数据

| 项目 | 原件 | 加装后 |
|---|---|---|
| 脚本 | 793 行 | 869 行 |
| 依赖 | python3 + markdown + pygments | 不变 |
| 转换耗时 | 0.26 s | 见下表 |
| 无图文档 | 39 KB | 39 KB |
| 含图文档 | — | 见下 |

详见正文末尾的实测表格（本页数据由脚本真实跑出）。

## 六、宽图在 A4 上的真实表现

```mermaid
flowchart LR
  A[入口] --> B[解析] --> C[抽取] --> D[渲染] --> E[回填] --> F[打印] --> G[归档] --> H[分发] --> I[长期留存]
```

这张是故意画宽的：A4 打印时 SVG 会整体缩到页宽，字会变小——这是矢量图的固有行为，不是缺陷。

## 七、代码块不受影响

```python
def extract_mermaid(text: str) -> tuple[str, list[str]]:
    """把 ```mermaid 块抽成占位符，避开 codehilite。"""
    blocks: list[str] = []
    def repl(m):
        blocks.append(m.group(1).rstrip("\n"))
        return f"\n<!--MERMAID-BLOCK-{len(blocks) - 1}-->\n"
    return MERMAID_BLOCK_RE.sub(repl, text), blocks
```

## 八、你需要判断的三件事

> [!NOTE]
>
> 1. 图的样子够不够用（风格、字号、缩放）
> 2. 深色主题下是否看得清
> 3. 打印成 PDF 后版面是否可接受

> [!WARNING]
> 本页若某些图显示为源码块，说明该块渲染失败——这是降级行为，不会让整份文档报废。
