# 图片服务迁移方案

> [!IMPORTANT]
> 把图片从自建存储迁到对象存储 + 图片处理服务，分三批灰度，全程可回滚。迁移期间业务无感知，单张图片最大延迟增加 80 ms。

## 一、背景与目标

现有图片服务跑在三台自建机器上，磁盘使用率已到 78%，且只支持缩略图一种尺寸。业务侧近半年新增了水印、格式转换、智能裁剪三个需求，自建方案每个都要单独开发。

| 维度 | 现状 | 迁移后 |
|---|---|---|
| 存储成本 | ¥4,200 / 月 | ¥1,800 / 月（按量） |
| 单机容量 | 3 × 2 TB，已用 78% | 无上限 |
| 处理能力 | 仅缩略图 | 缩放 / 水印 / 转码 / 裁剪 |
| 扩容耗时 | 采购 + 上架，约 3 天 | 分钟级 |
| 回滚方式 | 无 | 切回旧域名即可 |

## 二、总体架构

```mermaid
flowchart TD
  U[客户端] --> CDN[CDN 边缘节点]
  CDN -->|缓存命中| U
  CDN -->|未命中| OSS[(对象存储)]
  OSS --> P[图片处理服务]
  P -->|处理结果回写| OSS
  P --> M[元数据服务]
  M --> DB[(业务数据库)]
```

关键决策：**处理结果回写对象存储**，而不是每次请求实时处理。这样命中率高的尺寸只算一次，成本可控。

## 三、迁移流程

```mermaid
sequenceDiagram
  autonumber
  participant Ops as 运维
  participant Job as 迁移任务
  participant Old as 旧存储
  participant OSS as 对象存储
  participant Biz as 业务服务

  Ops->>Job: 触发批次（按目录）
  Job->>Old: 列举待迁移文件
  loop 每批 500 个
    Job->>Old: 读取原图
    Job->>OSS: 写入 + 校验 MD5
    OSS-->>Job: 确认
    Job->>Biz: 更新图片 URL 映射
  end
  Job-->>Ops: 批次报告
  Ops->>Biz: 切换读流量比例
```

## 四、迁移任务状态机

```mermaid
stateDiagram-v2
  state "待处理" as Pending
  state "迁移中" as Running
  state "已校验" as Verified
  state "已切换" as Switched
  state "已回滚" as RolledBack
  [*] --> Pending
  Pending --> Running: 分配批次
  Running --> Verified: 校验通过
  Running --> RolledBack: 校验失败
  Verified --> Switched: 读流量切换
  RolledBack --> Pending: 重试
  Switched --> [*]
```

## 五、数据模型

```mermaid
classDiagram
  class Image {
    +id
    +originalUrl
    +sha256
    +size
    +uploadedAt
  }
  class Variant {
    +id
    +imageId
    +spec
    +url
    +generatedAt
  }
  class MigrationTask {
    +id
    +batch
    +state
    +attempts
  }
  Image "1" --> "*" Variant : 生成
  MigrationTask "*" --> "*" Image : 处理
```

一个原图对应多个衍生规格，`spec` 形如 `w_800,h_800,q_85`。迁移任务与图片是多对多：同一张图可能因重试被多个批次处理。

## 六、全链路

```mermaid
flowchart LR
  A[上传] --> B[校验] --> C[入对象存储] --> D[生成变体] --> E[CDN 预热] --> F[更新映射] --> G[灰度切流] --> H[全量切换] --> I[旧存储下线]
```

这条链路的每个环节都有独立的重试与超时。注意这张图较宽，A4 打印时会整体缩放到页宽——矢量图的正常行为。

## 七、风险与回滚

> [!WARNING]
> 迁移期间新旧存储同时写入，任一侧失败都必须中止批次，否则会出现数据不一致。

主要风险与对策：

| 风险 | 影响 | 对策 |
|---|---|---|
| 大文件超时 | 批次卡住 | 单文件 30 s 上限，超时进重试队列 |
| MD5 不一致 | 图片损坏 | 写入后立即校验，失败即回滚该文件 |
| CDN 缓存旧图 | 用户看到旧内容 | 切换时带版本号刷新 |
| 映射更新失败 | 读请求 404 | 双写映射，保留旧记录 7 天 |

回滚只需把读流量切回旧域名，旧存储保留 30 天：

```bash
# 回滚到旧存储（幂等，可重复执行）
switch_read_traffic --from oss --to legacy --ratio 100
assert_no_404 --window 5m
```

## 八、验收清单

- 抽检 1000 张图，MD5 与旧存储一致
- 三种变体（缩略图 / 水印 / 转码）生成成功率 ≥ 99.9%
- 灰度 10% 流量 24 小时，P99 延迟不超过基线 + 100 ms
- 回滚演练一次，耗时 < 5 分钟
- 旧存储下线后，7 天内无回滚请求

---

以上方案由 md2html 生成，图表、目录、打印版式全部内联，单文件可直接分发给评审人。
