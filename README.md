# md2html

AI 花五分钟写了 2000 字的方案，发到群里，同事回一句"能不能发个 PDF"。

问题不在内容，在于 `.md` 这东西除了自己没人愿意点开。所以我把"转成能直接发出去的文件"这一步做成了命令：一条命令出个 HTML，样式内联、图内联，双击就能读，打印也能打，发给别人就是一个文件，不用教对方装什么。

## 出来长什么样

仓库里 `examples/demo.md` 是一份完整的迁移方案，生成一下就能看到效果：

```sh
md2html examples/demo.md --type report --meta "架构组 · 2026-12 · v1.0"
```

里面有流程图、时序图、状态机、类图、对比表格、代码块和提示框——一份方案文档通常需要的都在。

## 装

要 python3，加两个库：

```sh
python3 -m pip install markdown pygments
```

然后：

```sh
git clone https://github.com/scyrte/md2html
cd md2html
bash install.sh
```

**mermaid 那 3 MB 我没放进仓库。** Git 存这种压缩产物不合适，以后每升一个版本历史里就多背 3 MB。第一次用的时候自己下一下：

```sh
mkdir -p ~/.config/md2html
curl -L https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js \
  -o ~/.config/md2html/mermaid.min.js
```

不下也能用，就是图的位置显示成代码块。

## 更新

装过就不用再 clone 了，在仓库目录里拉一下、再跑一遍安装脚本：

```sh
git pull && bash install.sh
```

`install.sh` 是幂等的，重复跑没有副作用。之所以还要再跑一次，是因为主题 CSS 是拷进 `~/.config/md2html/` 的——不跑的话旧样式会留着，换主题就看不到效果。

新版本在 [Releases](https://github.com/scyrte/md2html/releases)。想收通知就在仓库右上 Watch 里只勾 **Releases**，发版会寄到你邮箱；不想加通知也可以订 RSS：`https://github.com/scyrte/md2html/releases.atom`。

## 用

```sh
md2html 报告.md                                    # 生成 报告.html
md2html 报告.md --type report --meta "作者 · 日期"   # 加个头
md2html 报告.md --toc top                         # 目录放正文顶上
```

类型有五种，按文档性质挑：`doc`、`guide`（操作步骤）、`report`（报告 / 评审）、`compare`（方案对比）、`deck`（演示）。默认 `doc`。

其他参数 `md2html --help` 都有，没几行。

## 关于图

在 md 里正常写图就行：

````markdown
```mermaid
flowchart LR
  A[上传] --> B[校验] --> C[入库]
```
````

生成时这些块会被抽出来，图在浏览器打开的那一刻渲染。深浅色各渲一套，跟着系统主题切；**打印时强制用浅色那套**，不然黑底白线的图打到纸上就是一团墨。

写错了也不至于让整份文档报废——那张图的位置会留下源码和错误原因，其他部分照常。

状态图建议用英文 id 配中文标签（`state "已装" as Installed`）。中文直接当状态名，mermaid 的布局会挤成一团，我踩过。

## 打印

`Ctrl+P`，另存 PDF。版式是按 A4 调过的：标题不会被挤到页底，表格和代码块不会从中间断开，代码高亮在纸上也保得住颜色。

宽图会整体缩到页宽，字会变小——矢量的固有行为，不是 bug。

## 谢谢

图是 [mermaid](https://github.com/mermaid-js/mermaid)，样式是 [github-markdown-css](https://github.com/sindresorhus/github-markdown-css)，解析和代码高亮分别是 [Python-Markdown](https://github.com/Python-Markdown/markdown) 和 [Pygments](https://pygments.org/)。都是 MIT / BSD，产物里保留了署名。

滚动进度条和窄屏下的目录抽屉，灵感来自 [haidang1810 的 md2html](https://github.com/haidang1810/md2html)，代码是自己写的。

如果这个工具帮到你，可以[请我喝咖啡](https://ifdian.net/a/sunbeach)。

## 协议

MIT。
