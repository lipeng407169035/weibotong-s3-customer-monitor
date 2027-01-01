import { useEffect, useState } from 'react';
import { Activity, Bell, RefreshCw, ShieldCheck } from 'lucide-react';
import { api } from '../api';
import type { AdminSettingsResponse } from '../types';

interface AdminConsoleViewProps {
  onConfigChanged: () => void;
}

export function AdminConsoleView({ onConfigChanged }: AdminConsoleViewProps) {
  const [data, setData] = useState<AdminSettingsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [s2Amount, setS2Amount] = useState(50000);

  async function load() {
    setLoading(true);
    try {
      const res = await api.adminSettings();
      setData(res);
      const s2Row = res.settings.find((s) => s.key === 'include_s2_min_amount');
      if (s2Row && typeof s2Row.value_json.min_amount === 'number') {
        setS2Amount(s2Row.value_json.min_amount);
      }
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  if (loading || !data) {
    return <div className="panel">正在加载 L1 系统配置与审计数据...</div>;
  }

  const s2Setting = data.settings.find((s) => s.key === 'include_s2_min_amount');
  const eipSetting = data.settings.find((s) => s.key === 'eip_verify_enabled');
  const s2Enabled = Boolean(s2Setting?.value_json.enabled);
  const eipEnabled = Boolean(eipSetting?.value_json.enabled);

  async function toggleS2(nextEnabled: boolean) {
    setBusy(true);
    setMessage('');
    try {
      await api.updateSetting('include_s2_min_amount', { enabled: nextEnabled, min_amount: s2Amount });
      await load();
      onConfigChanged();
      setMessage(
        nextEnabled
          ? `已热启用高优 S2 监控（≥ ¥${s2Amount.toLocaleString()}），商机池与驾驶舱已即时刷新`
          : '已切换回严格仅盯全量 S3 模式，看板已即时刷新'
      );
    } finally {
      setBusy(false);
    }
  }

  async function toggleEip(nextEnabled: boolean) {
    setBusy(true);
    setMessage('');
    try {
      await api.updateSetting('eip_verify_enabled', { enabled: nextEnabled });
      await load();
      onConfigChanged();
      setMessage(nextEnabled ? '已开启 EIP 只读出货防误催核验' : '已关闭 EIP 只读出货核验');
    } finally {
      setBusy(false);
    }
  }

  async function runSync() {
    setBusy(true);
    setMessage('');
    try {
      const res = await api.triggerSync();
      await load();
      onConfigChanged();
      setMessage(`全量同步完成：${JSON.stringify(res.stats)}`);
    } finally {
      setBusy(false);
    }
  }

  async function sendHeartbeat() {
    setBusy(true);
    setMessage('');
    try {
      const res = await api.testHeartbeat();
      await load();
      setMessage(`已触发周一存活确认心跳（状态：${res.delivery_status}，已写入下方企业微信日志）`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      {message && (
        <div
          role="status"
          style={{
            padding: '0.7rem 1rem',
            marginBottom: '1rem',
            borderRadius: '8px',
            background: '#ecfdf5',
            border: '1px solid #a7f3d0',
            color: '#047857',
            fontSize: '0.86rem',
          }}
        >
          {message}
        </div>
      )}

      <div className="panel">
        <div className="panel-header">
          <div>
            <h2>热配置开关（L1 管理员实时生效，无需重启或改代码）</h2>
            <div className="panel-sub">已按 v1.2 定稿方案锁定：强制出站脱敏不可关闭</div>
          </div>
          <div style={{ display: 'flex', gap: '0.5rem' }}>
            <button type="button" className="btn btn-secondary btn-sm" onClick={sendHeartbeat} disabled={busy}>
              <Bell size={14} />
              测试周一存活心跳
            </button>
            <button type="button" className="btn btn-primary btn-sm" onClick={runSync} disabled={busy}>
              <RefreshCw size={14} />
              立即执行全量同步
            </button>
          </div>
        </div>

        <div className="switch-row">
          <div>
            <strong>监控池范围：纳入高金额 S2 立项商机（`include_s2_min_amount`）</strong>
            <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              默认关闭（严格仅盯全量 S3）；开启后自动纳入预计金额 ≥ 设定阈值的 S2 项目。
            </div>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <input
              type="number"
              className="text-input"
              style={{ width: 120 }}
              value={s2Amount}
              step={10000}
              min={10000}
              onChange={(e) => setS2Amount(Number(e.target.value))}
              aria-label="S2 金额门槛"
            />
            <button
              type="button"
              className={`btn btn-sm ${s2Enabled ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => toggleS2(!s2Enabled)}
              disabled={busy}
            >
              {s2Enabled ? '当前：已开启（点击关闭）' : '当前：仅盯 S3（点击开启）'}
            </button>
          </div>
        </div>

        <div className="switch-row">
          <div>
            <strong>EIP 出货只读核验开关（`eip_verify_enabled`）</strong>
            <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              对停滞 ≥14 天的商机交叉比对 EIP 出货单，命中则标出“疑似已出货，先核单再催单”。
            </div>
          </div>
          <button
            type="button"
            className={`btn btn-sm ${eipEnabled ? 'btn-primary' : 'btn-secondary'}`}
            onClick={() => toggleEip(!eipEnabled)}
            disabled={busy}
          >
            {eipEnabled ? '当前：已开启' : '当前：已关闭'}
          </button>
        </div>

        <div className="switch-row">
          <div>
            <strong>DeepSeek 强制内网出站脱敏网关（合规红线锁死）</strong>
            <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              发送至 DeepSeek 官方 API 前自动替换甲方真名、中间商名、联系人、手机号与精确金额，禁止在前端关闭。
            </div>
          </div>
          <span className="badge badge-success">
            <ShieldCheck size={14} /> 强制开启
          </span>
        </div>
      </div>

      <div className="grid-2">
        <div className="panel">
          <div className="panel-header">
            <h2>外部 API 调用量与 180 天缓存控费统计</h2>
            <Activity size={16} color="#64748b" />
          </div>
          <div className="table-wrapper" tabIndex={0} role="region" aria-label="外部 API 用量表">
            <table className="data-table">
              <thead>
                <tr>
                  <th>数据源</th>
                  <th>调用次数</th>
                  <th>缓存命中</th>
                  <th>估算费用 (¥)</th>
                </tr>
              </thead>
              <tbody>
                {data.api_usage.map((u) => (
                  <tr key={u.provider}>
                    <th>{u.provider}</th>
                    <td data-label="调用次数">{u.calls}</td>
                    <td data-label="缓存命中">{u.cache_hits}</td>
                    <td data-label="估算费用">¥{u.estimated_cost_cny.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="panel">
          <div className="panel-header">
            <h2>3 级 RBAC 账号与企微 ID 映射（支持 20 人）</h2>
          </div>
          <div className="table-wrapper" tabIndex={0} role="region" aria-label="账号权限映射表">
            <table className="data-table">
              <thead>
                <tr>
                  <th>姓名</th>
                  <th>级别</th>
                  <th>部门</th>
                  <th>CRM 归属 ID</th>
                  <th>企微 ID</th>
                </tr>
              </thead>
              <tbody>
                {data.users.map((u) => (
                  <tr key={u.id}>
                    <th>{u.display_name}</th>
                    <td data-label="级别">
                      <span className="badge badge-brand">{u.role_level}</span>
                    </td>
                    <td data-label="部门">{u.department_name}</td>
                    <td data-label="CRM ID">{u.crm_sales_id || '-'}</td>
                    <td data-label="企微 ID">{u.wecom_userid || '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div className="panel">
        <div className="panel-header">
          <h2>企业微信推送记录（高危告警 / 周一心跳 / 运维独立报错）</h2>
          <span className="panel-sub">测试期为 dry_run 模式，接入企微 Secret 后实时发送</span>
        </div>
        <div className="table-wrapper" tabIndex={0} role="region" aria-label="企业微信推送日志">
          <table className="data-table">
            <thead>
              <tr>
                <th>时间 (UTC)</th>
                <th>类型</th>
                <th>接收人 (企微 ID)</th>
                <th>标题与摘要</th>
                <th>投递状态</th>
              </tr>
            </thead>
            <tbody>
              {data.alert_logs.map((a) => (
                <tr key={a.id}>
                  <th>{a.created_at.slice(0, 16).replace('T', ' ')}</th>
                  <td data-label="类型">
                    <span
                      className={`badge ${
                        a.alert_type === 'high_priority'
                          ? 'badge-danger'
                          : a.alert_type === 'monday_heartbeat'
                            ? 'badge-success'
                            : 'badge-warning'
                      }`}
                    >
                      {a.alert_type}
                    </span>
                  </td>
                  <td data-label="接收人">{a.recipient_userids}</td>
                  <td data-label="内容">
                    <strong>{a.title}</strong>
                    <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', whiteSpace: 'pre-line' }}>
                      {a.body}
                    </div>
                  </td>
                  <td data-label="状态">
                    <span className="badge badge-neutral">{a.delivery_status}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="panel">
        <div className="panel-header">
          <h2>DeepSeek 出站脱敏审计日志（验证零明文客户名外泄）</h2>
        </div>
        <div className="table-wrapper" tabIndex={0} role="region" aria-label="AI 脱敏审计表">
          <table className="data-table">
            <thead>
              <tr>
                <th>项目 ID</th>
                <th>模型</th>
                <th>替换敏感词数</th>
                <th>零泄密自检</th>
                <th>出站脱敏文本抽样</th>
              </tr>
            </thead>
            <tbody>
              {data.ai_audit_logs.map((lg) => (
                <tr key={lg.id}>
                  <th>#{lg.project_id}</th>
                  <td data-label="模型">{lg.model_name}</td>
                  <td data-label="替换数">{lg.replaced_token_count} 处</td>
                  <td data-label="自检">
                    <span className={`badge ${lg.raw_leak_check_passed ? 'badge-success' : 'badge-danger'}`}>
                      {lg.raw_leak_check_passed ? '通过' : '拦截'}
                    </span>
                  </td>
                  <td data-label="脱敏抽样" style={{ fontFamily: 'var(--font-mono)', fontSize: '0.76rem' }}>
                    {lg.sanitized_prompt_preview}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
