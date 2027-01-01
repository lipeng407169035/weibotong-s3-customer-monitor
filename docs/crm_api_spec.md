# 自研 CRM 只读 API 对接规范（给 CRM 研发同事）

S3 客户监控系统仅对自研 CRM 发起**内网只读拉取（每小时/每日定时同步）**，**绝不反向写入 CRM**。

## 1. 请求约定

- **接口路径**：`GET {CRM_API_BASE_URL}/api/v1/opportunities`
- **认证方式**：`Authorization: Bearer <CRM_API_TOKEN>`（只读账号/应用凭证）
- **查询参数**：
  - `stage`：必填，默认 `S3`；当管理员在看板开启高金额 S2 开关时，传入 `S3,S2`
  - `s2_min_amount`：可选，例如 `50000`（当包含 S2 时由服务端或本系统过滤）

## 2. 期望返回 JSON 示例（脱敏样例）

```json
{
  "code": 0,
  "data": [
    {
      "project_id": "CRM-2026-S3-001",
      "project_name": "某重点高校科研影像共享存储项目",
      "stage": "S3",
      "customer_name": "华东示范大学",
      "reseller_name": "上海恒通信息系统集成有限公司",
      "product_model": "TVS-h1288X-W1250-16G-CN",
      "estimated_amount": 185000.0,
      "industry": "教育",
      "province": "上海",
      "city": "上海市",
      "owner_id": "SALES_EAST_01",
      "owner_name": "林明",
      "owner_email": "linming@weibotong.cn",
      "owner_wecom_id": "linming_wx",
      "department_code": "EAST",
      "entered_stage_at": "2026-12-05",
      "expected_close_date": "2027-01-20",
      "last_followup_at": "2026-12-20T14:30:00",
      "followups": [
        {
          "id": "FU-001-3",
          "author_name": "林明",
          "recorded_at": "2026-12-20T14:30:00",
          "content": "课题组认可 ZFS 快照与万兆并发方案，反馈在等设备处采购审批。",
          "is_system_event": false
        }
      ]
    }
  ]
}
```

## 3. 字段映射说明

如自研 CRM 现有接口字段名与上表略有差异，**无需 CRM 改接口**，只需提供贵司真实字段名映射表，我们在 [`backend/app/providers/crm_provider.py`](../backend/app/providers/crm_provider.py) 的 `HttpCRMProvider` 中直接适配即可。
