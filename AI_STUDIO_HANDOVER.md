# 威博通 S3 客户监控系统 — 接续开发与 Google AI Studio 导入交接文档

> **用途说明**：本文档专为**移交下一位开发者**及**直接导入 Google AI Studio 继续开发**编写。打包源码已剔除 `node_modules/`、`.venv/`、`vendor/` 与数据库临时文件，体积精简，可直接上传或推送 Git 仓库后导入。

---

## 1. 给 Google AI Studio 的“一键开场提示词”（直接复制使用）

接手人在 **Google AI Studio** 中新建对话（或导入本仓库/上传源码包）后，可直接粘贴以下内容作为开场指令：

```text
你正在接手开发「威博通（QNAP 中国大陆）S3 客户监控系统」的一期已跑通代码库，准备进入联调上线与二期迭代。
请先阅读根目录的 AI_STUDIO_HANDOVER.md，并严格遵守以下不可突破的业务与合规红线：
1. 【精准盯盘定位】以自研 CRM 内 stage=S3（及可热配置的高金额 S2）商机为靶心，只读同步 CRM，绝不反向回写 CRM。
2. 【数据不出境与强制脱敏】部署于公司内网 QNAP NAS 虚拟机（Ubuntu 24.04 + Docker Compose + PostgreSQL 16）；调用 DeepSeek 官方 API 前必须经过 backend/app/services/ai_engine.py 的 OutboundSanitizer 强制脱敏（替换甲方真名、中间商名、联系人、手机号、邮箱、单号与精确金额），严禁关闭脱敏开关。
3. 【外部数据源红线】严禁编写任何政府采购网（ccgp.gov.cn）或招聘网爬虫；标讯仅走合规商业聚合 API（剑鱼/千里马/阿里云市场/企查查标讯），中间商风控走企查查开放平台 API（带 180 天本地缓存）。
4. 【强信创规则】对已有 S3 甲方，标讯命中强信创/国产化锁定（鲲鹏/海光/麒麟/统信/国密/国办发〔2025〕34号）必须触发“强信创丢单红警”而非机会加分；自动过滤纯软件年维保与物业等伪机会。
5. 【3 级 RBAC 与零地图授权费】后端严格隔离 L1（全局）/ L2（大区团队）/ L3（个人）数据权限；前端图表使用 ECharts + 公开 GeoJSON（严禁引入高德/百度/腾讯商业地图 SDK，避免 ¥5 万/年商用授权费）。

请先确认你已理解当前架构、目录结构和测试方式，然后告诉我接下来你要修改或新增哪个模块。
```

---

## 2. 如何导入 Google AI Studio（最省心操作指引）

* **推荐方式 A（GitHub 导入）**：将本压缩包解压后推送到一个私有 GitHub 仓库，在 Google AI Studio 中直接关联/导入该仓库，并将本文件 `AI_STUDIO_HANDOVER.md` 设为首读文档。
* **推荐方式 B（直接上传文件）**：若在 Google AI Studio 对话框直接上传文件，建议优先上传以下核心源码（总计不到 20 个文本文件，远低于上下文上限，效果最佳）：
  * 必传文档：`AI_STUDIO_HANDOVER.md`、`docs/crm_api_spec.md`、`docs/it_ops_checklist.md`
  * 后端核心：`backend/app/models/entities.py`、`backend/app/api/routes.py`、`backend/app/services/sync_orchestrator.py`、`backend/app/services/scoring_engine.py`、`backend/app/services/ai_engine.py`、`backend/app/services/wecom_notifier.py`
  * 适配器层：`backend/app/providers/*.py`
  * 前端核心：`frontend/src/App.tsx`、`frontend/src/types.ts`、`frontend/src/api.ts`、`frontend/src/index.css`、`frontend/src/components/*.tsx`
  * 示例数据：`samples/*.json`
* **切勿上传的目录**：`node_modules/`、`.venv/`、`vendor/`、`dist/`、`__pycache__/`、`*.db`（本压缩包已全部自动排除）。

---

## 3. 项目技术栈与目录地图

| 层级 | 技术栈 | 说明 |
| :--- | :--- | :--- |
| **后端 API 与调度** | Python 3.12 + FastAPI + SQLAlchemy 2.0 + APScheduler | 支持生产 PostgreSQL 16 与本地 SQLite 零配置切换 |
| **认证与权限** | JWT (`python-jose`) + `bcrypt` + 3 级 RBAC | 一期独立账密登录（绑定 `crm_sales_id` / `wecom_userid`）；二期扩展企微 SSO |
| **前端 Web 看板** | Vite + React 18 + TypeScript + Vanilla CSS + ECharts + Lucide | 响应式表格、原生 `<dialog>` 双轨详情弹窗、零收费地图图表 |
| **内网部署** | Docker Compose（PostgreSQL 16 + FastAPI + Nginx） | QNAP NAS Virtualization Station（Ubuntu 24.04，4C/8G/50G） |

```text
s3-customer-monitor/
├── AI_STUDIO_HANDOVER.md              # 本交接文档（AI Studio 首读）
├── README.md                          # 快速启动说明
├── docker-compose.yml                 # 生产内网一键部署编排
├── .env.example                       # 环境变量模板（含所有外部 API 与开关说明）
├── docs/
│   ├── crm_api_spec.md                # 自研 CRM 只读接口约定与返回样例（给 CRM 研发）
│   └── it_ops_checklist.md            # QNAP NAS VM、出站防火墙白名单、企微与每日备份清单
├── samples/                           # 可直接编辑的联调 JSON 样本库与自定义测试 Key
│   ├── crm_opportunities_sample.json  # 自研 CRM S3/S2 商机与结构化跟进样例
│   ├── tender_jianyu_sample.json      # 剑鱼标讯 5 阶段 + 强信创 + 竞品 + 噪音样例
│   ├── tender_qianlima_sample.json    # 千里马标讯异构字段样例（验证多供应商归一化）
│   ├── qcc_risk_sample.json           # 企查查 ECIInfoOverview 五维风控官方结构样例
│   ├── eip_shipment_sample.json       # EIP 出货防误催核验样例
│   └── test_keys.json                 # 本地模拟网关全套测试 Token / AppKey / Secret
├── scripts/
│   ├── mock_external_gateway.py       # 本地模拟外部 API 网关（端口 8099，含真实企查查 MD5 验签）
│   └── poc_benchmark.py               # 20 客户标讯供应商横向 POC 评测脚本
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py                    # FastAPI 入口、APScheduler 定时任务（早8/午14同步 + 周一8:30心跳）、SPA 托管
│   │   ├── core/
│   │   │   ├── config.py              # Pydantic Settings 环境变量配置
│   │   │   ├── database.py            # SQLAlchemy 2.0 引擎与 Session
│   │   │   └── security.py            # JWT / bcrypt / L1-L2-L3 可见范围过滤 (visible_owner_crm_ids)
│   │   ├── models/
│   │   │   └── entities.py            # 13 张核心 ORM 数据表
│   │   ├── providers/                 # 插件化外部数据源适配器层（换供应商只改配置不改业务）
│   │   │   ├── crm_provider.py        # MockCRMProvider + HttpCRMProvider（自研 CRM 只读）
│   │   │   ├── tender_provider.py     # MockTenderProvider + CommercialHttpTenderProvider（剑鱼/千里马/阿里云/企查查标讯）
│   │   │   ├── qcc_provider.py        # MockQccProvider + QccOpenApiProvider（真实 MD5 签名 + 五维风控解析）
│   │   │   └── eip_provider.py        # MockEIPProvider + HttpEIPProvider（EIP 出货防误催）
│   │   ├── services/
│   │   │   ├── scoring_engine.py      # 国内政教打分、强信创红警、伪机会降噪、同终端多中间商撞单检测
│   │   │   ├── ai_engine.py           # OutboundSanitizer 强制出站脱敏网关 + DeepSeekAnalyzer
│   │   │   ├── wecom_notifier.py      # 企业微信推送、Dry-Run、周一存活心跳、运维独立报错通道
│   │   │   └── sync_orchestrator.py   # 初始种子数据 + 端到端同步流水线（含 180 天 QCC 缓存）
│   │   └── api/
│   │       └── routes.py              # 全量 REST 接口（后端强制校验 L1/L2/L3 权限）
│   └── tests/
│       ├── test_monitoring_system.py  # 6 项核心业务、RBAC、脱敏与 SPA 单元测试
│       └── test_real_http_adapters.py # 4 项真实 HTTP 适配器、MD5 签名与多厂商解析集成测试
└── frontend/
    ├── Dockerfile
    ├── nginx.conf
    ├── package.json
    ├── vite.config.ts
    └── src/
        ├── App.tsx                    # 主布局与 5 大视图（驾驶舱/S3商机/标讯竞品/中间商风控/L1运维台）
        ├── api.ts                     # 带 JWT 鉴权的统一 Fetch 客户端
        ├── types.ts                   # 全量 TypeScript 数据类型定义
        ├── index.css                  # Vanilla CSS 企业级设计系统（含 @container 响应式表格与原生 dialog 样式）
        └── components/
            ├── LoginView.tsx          # 语义化登录页（内置 L1/L2/L3 演示账号快捷切换）
            ├── EChartsPanel.tsx       # 自适应 ECharts 图表封装
            ├── ProjectDetailDialog.tsx # 原生 <dialog> 双轨详情弹窗（CRM跟进×标讯风控 + 脱敏审计原文 + 别名/反馈）
            └── AdminConsoleView.tsx   # L1 专属热配置台（S2门槛/EIP开关/同步/心跳/API控费/企微与脱敏日志）
```

---

## 4. 数据库核心表结构（13 张表，见 `backend/app/models/entities.py`）

1. **`departments`** & **`users`**：组织架构与 20 人 3 级 RBAC 账号表（绑定 `role_level`、`crm_sales_id`、`wecom_userid`）。
2. **`customer_entities`**：去重后的甲方主体池，含 `aliases`（JSON 数组，支持补充高校院系/信息中心别名）。
3. **`reseller_entities`** & **`reseller_risk_events`**：去重后的中间商主体池（含 `qcc_base_cached_at` 180 天缓存时间、`risk_level` 红黄绿灯、`crm_reported_count / crm_won_count` 报备赢单率参考）及企查查五维风控事件明细。
4. **`projects`** & **`followup_records`**：CRM 同步的 S3（及可选高金额 S2）商机与带时间戳/录入人的结构化跟进列表，记录 `has_strong_xinchuang_alert`、`has_multi_si_conflict`、`eip_suspected_shipped` 及 AI 交叉核验结果。
5. **`tender_notices`** & **`project_tender_links`**：商业标讯表（含评分拆解、竞品命中、强信创标记、伪机会降噪标记）及与项目的审核关联表（`pending / confirmed / false_positive`）。
6. **`ai_analysis_logs`**：DeepSeek 出站脱敏审计日志（记录替换敏感词数、零泄密自检结果与脱敏后提示词抽样）。
7. **`alert_logs`**：企业微信告警、日报、周一存活心跳与运维报错日志。
8. **`system_settings`** & **`api_usage_logs`**：L1 热配置项（`include_s2_min_amount`、`eip_verify_enabled`、`scoring_rules`、`ai_analysis_config`）与外部 API 调用及缓存命中控费统计。

---

## 5. 全量 REST API 速查（`backend/app/api/routes.py`）

| 方法与路径 | 权限 | 用途 |
| :--- | :--- | :--- |
| `POST /api/auth/login`、`GET /api/auth/me` | 公开 / 登录 | 账号密码登录获取 JWT / 获取当前用户信息 |
| `GET /api/dashboard/overview` | L1/L2/L3 | 驾驶舱 KPI、省市与行业分布、标讯五阶段统计、高危预警队列 |
| `GET /api/projects`、`GET /api/projects/{id}` | L1/L2/L3 | 商机列表筛选 / 双轨详情（含结构化跟进、标讯、企查查风控、AI 脱敏审计） |
| `POST /api/projects/{id}/feedback` | L1/L2/L3 | 业务员快捷反馈停滞/核单状态（不回写 CRM） |
| `POST /api/customers/{id}/aliases` | L1/L2/L3 | 补充甲方下属院系/简称别名 |
| `GET /api/tenders`、`PATCH /api/tender-links/{id}/review` | L1/L2/L3 | 标讯与竞品情报查询 / 确认关联或标为误报 |
| `GET /api/resellers` | L1/L2/L3 | 中间商企查查风控中心（红黄绿灯 + `<5%` 低赢单率提示） |
| `GET /api/admin/settings`、`PUT /api/admin/settings/{key}` | **仅 L1** | 查看与热更新 S2 金额门槛、EIP 开关、打分规则、API 用量与日志 |
| `POST /api/admin/sync`、`POST /api/admin/test-heartbeat` | **仅 L1** | 手动触发全量同步 / 发送周一存活测试心跳 |

---

## 6. 本地开发环境一键启动与测试

### 6.1 安装依赖并运行 10 项全量自动化测试
```bash
# 1. 后端环境
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest -v tests/
# 预期：10 passed（含 6 项业务/RBAC/脱敏单测 + 4 项真实 HTTP/MD5 联调集成测试）

# 2. 前端构建
cd ../frontend
npm install
npm run build
```

### 6.2 本地真实 HTTP 联调启动（体验本地模拟网关 + 真实适配器）
```bash
# 终端 1：启动本地模拟外部 API 网关（读取 samples/*.json，校验 test_keys.json 与企查查 MD5）
backend/.venv/bin/python3 scripts/mock_external_gateway.py

# 终端 2：配置 .env 后启动主服务（默认内置测试账号密码 Weibotong@2027：admin / mgr_east / linming）
cp .env.example backend/.env
# 若使用本地模拟网关，请按 samples/test_keys.json 填入 CRM/标讯/企查查/EIP 的 127.0.0.1:8099 地址与测试 Key
cd backend && .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8080
```

### 6.3 公司内网 QNAP NAS 虚拟机生产部署（Docker Compose）
```bash
cp .env.example .env
# 编辑 .env 填入真实内网 CRM 地址、外部标讯/企查查/DeepSeek/企微正式密钥
docker compose up -d --build
```

---

## 7. 下一阶段接续开发清单（Backlog，供接手人 / AI Studio 直接领任务）

1. **接入真实自研 CRM API**：拿到贵司 CRM 脱敏返回 JSON 后，核对 `backend/app/providers/crm_provider.py` 中 `HttpCRMProvider` 的字段名映射，并在 `.env` 中配置内网只读凭证。
2. **标讯与企查查供应商 POC 实测与切换**：用 `scripts/poc_benchmark.py` 跑 20 个真实政教客户对比剑鱼、千里马、阿里云市场与企查查标讯，选定后将正式 `API_BASE_URL`、`API_KEY` 写入 `.env`；如需适配特定返回字段，仅需修改 `tender_provider.py` / `qcc_provider.py`。
3. **开启 DeepSeek 正式调用与企业微信实发**：在 `.env` 填入 `DEEPSEEK_API_KEY`（已自带强制出站脱敏与零泄密审计），并由运维创建企微自建应用后填入 `WECOM_CORP_ID / AGENT_ID / SECRET`、将 `WECOM_DRY_RUN=false`。
4. **二期功能迭代（建议按优先级推进）**：
   * **企业微信扫码 / 工作台免密 SSO 登录**：复用 `users.wecom_userid` 映射，新增 `/api/auth/wecom/callback`；
   * **挂接现有 PMDAI 工作台**：对外提供免密跳转入口并将高危告警同步至 PMDAI 通知中心；
   * **竞品中标渠道分析报表 & 周年复购提醒**：参考美区 `tender-agent` 规则，对大额成交项目满 1/2/3 周年前 60 天自动触发回访提醒；
   * **规则可视化编辑器**：在 `AdminConsoleView.tsx` 中为 `scoring_rules` 增加前端表单编辑（当前已支持通过 `PUT /api/admin/settings/scoring_rules` 热更新）。
5. **合规上线前必查**：确认生产环境不对外暴露公网端口、PostgreSQL 每日 `pg_dump` 备份生效（见 `docs/it_ops_checklist.md`）、`ai_analysis_logs` 中 `raw_leak_check_passed` 保持 100% 为 `true`。
