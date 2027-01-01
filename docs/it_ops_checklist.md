# IT 运维与内网部署清单（QNAP NAS 虚拟机 · Ubuntu 24.04）

## 1. 虚拟机与容器环境
- **平台**：公司内网 QNAP NAS Virtualization Station（或内网服务器）
- **操作系统**：Ubuntu Server 24.04 LTS（4 核 CPU / 8 GB 内存 / 50 GB 硬盘）
- **基础软件**：安装 Docker Engine 与 `docker compose` 插件
- **启动方式**：
  ```bash
  cp .env.example .env
  # 编辑 .env 填写内网 CRM、企微与外部 API 密钥
  docker compose up -d --build
  ```

## 2. 网络防火墙白名单（只出不进，不对外开公网端口）
- **入站**：仅限公司内网（及公司 VPN）访问 `WEB_PORT`（默认 `8080`）
- **出站（仅需放行 HTTPS 443）**：
  1. 公司内网自研 CRM API 地址（及可选 EIP 只读出货接口）
  2. `api.deepseek.com`（DeepSeek 官方 API，已强制经内网出站脱敏网关）
  3. `qyapi.weixin.qq.com`（企业微信自建应用推送）
  4. `api.qichacha.com`（企查查开放平台 API）
  5. 所选商业标讯聚合平台 API 域名（阿里云市场 / 剑鱼标讯 / 千里马）

## 3. 企业微信自建应用配置
1. 登录企业微信管理后台 → **应用管理** → **创建自建应用**（名称建议：`S3客户监控助手`）；
2. 获取 `CorpID`、`AgentID`、`Secret` 填入 `.env`；
3. 将 `WECOM_DRY_RUN=false` 后，由 L1 管理员在看板「规则与运维台」点击 **测试周一存活心跳** 验证收到消息；
4. 运维人员企微 ID 填入 `WECOM_MAINTAINER_USERIDS`（所有系统报错仅推运维，不打扰业务）。

## 4. 数据库每日自动备份（保留 30 天）
在宿主机 `crontab -e` 添加每日凌晨 03:00 自动备份：
```cron
0 3 * * * docker exec wbt-s3-postgres pg_dump -U s3_admin s3_monitor | gzip > /opt/s3-customer-monitor/deploy/backups/s3_monitor_$(date +\%F).sql.gz && find /opt/s3-customer-monitor/deploy/backups -name "*.sql.gz" -mtime +30 -delete
```
同时建议在 QNAP Virtualization Station 开启每周一次整机快照。

## 5. 20 客户标讯供应商 POC 横评工具
拿到各家试用 Key 后，用脱敏的 20 家真实政教客户名单运行：
```bash
python3 scripts/poc_benchmark.py --sample-file scripts/sample_20_entities.txt
```
对比三家在**采购意向命中率、高校覆盖率、预算字段完整度**上的表现，优胜者直接写入 `.env` 即可切换，无需改代码。
