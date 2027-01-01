# 威博通（QNAP 中国大陆）S3 客户监控系统

以自研 CRM 在途 S3（及可热配置高金额 S2）商机为靶心，融合国内政教全周期标讯、企查查中间商五维风控、EIP 出货防误催核验、DeepSeek 强制脱敏交叉核验与企业微信精准推送的内网监控平台。

- **接续开发与 Google AI Studio 导入指南**：请直接阅读 [`AI_STUDIO_HANDOVER.md`](./AI_STUDIO_HANDOVER.md)
- **自研 CRM 接口对接规范**：[`docs/crm_api_spec.md`](./docs/crm_api_spec.md)
- **QNAP NAS 虚拟机内网运维清单**：[`docs/it_ops_checklist.md`](./docs/it_ops_checklist.md)
- **自定义示例 JSON 与测试 Key**：[`samples/`](./samples/)

## 快速验证
```bash
cd backend && python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pytest -v tests/
```

## 内网 Docker 一键部署
```bash
cp .env.example .env
# 编辑 .env 填入真实内网 CRM / 标讯 / 企查查 / DeepSeek / 企微配置
docker compose up -d --build
```
