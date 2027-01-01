import { useState, type FormEvent } from 'react';
import { ShieldCheck, Radio, Lock, Cpu } from 'lucide-react';
import { api, setStoredToken } from '../api';
import type { UserInfo } from '../types';

interface LoginViewProps {
  onSuccess: (user: UserInfo) => void;
}

const DEMO_ACCOUNTS = [
  { label: 'L1 高管（全量）', username: 'admin' },
  { label: 'L2 华东经理', username: 'mgr_east' },
  { label: 'L3 林明（个人）', username: 'linming' },
];

export function LoginView({ onSuccess }: LoginViewProps) {
  const [username, setUsername] = useState('admin');
  const [password, setPassword] = useState('Weibotong@2027');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await api.login(username, password);
      setStoredToken(res.access_token);
      onSuccess(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : '登录失败，请检查账号密码');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-shell">
      <section className="auth-brand-panel" aria-label="系统定位说明">
        <div className="brand-mark">
          <div className="brand-logo-box" aria-hidden="true">
            Q
          </div>
          <span>威博通 · QNAP 中国大陆</span>
        </div>

        <div className="auth-hero">
          <h1>S3 重点客户双轨监控系统</h1>
          <p>
            以自研 CRM 在途 S3 商机为靶心，实时联动国内政教全周期标讯、企查查中间商风控与 DeepSeek 脱敏交叉核验，守住大单转化与回款安全。
          </p>
          <ul className="auth-pillars">
            <li>
              <Radio size={18} style={{ flexShrink: 0, marginTop: 2 }} />
              <span>甲方五阶段标讯追踪：提前 1~3 个月捕获采购意向公开、截标倒计时与强信创红警</span>
            </li>
            <li>
              <ShieldCheck size={18} style={{ flexShrink: 0, marginTop: 2 }} />
              <span>中间商企查查风控体检：司法涉诉、失信被执行、欠税、高管变更与 180 天本地缓存控费</span>
            </li>
            <li>
              <Cpu size={18} style={{ flexShrink: 0, marginTop: 2 }} />
              <span>DeepSeek 强制出站脱敏网关：敏感客户名与报价不离内网，自动核验外部标讯与跟进偏差</span>
            </li>
            <li>
              <Lock size={18} style={{ flexShrink: 0, marginTop: 2 }} />
              <span>3 级 RBAC 权限隔离与内网部署：一期独立账密登录，二期无缝切企业微信扫码免密</span>
            </li>
          </ul>
        </div>

        <div className="auth-footer-note">
          内网部署模式（QNAP NAS VM / Docker）· 数据不出境 · 仅出站合规接口
        </div>
      </section>

      <main className="auth-form-panel">
        <div className="auth-card">
          <h2>账号登录</h2>
          <p className="auth-card-sub">一期采用独立账号密码验证（已绑定 CRM 归属与企微 ID）</p>

          {error && (
            <div className="alert-banner" role="alert">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit}>
            <div className="form-field">
              <label htmlFor="login-username">用户名</label>
              <input
                id="login-username"
                name="username"
                type="text"
                className="text-input"
                autoComplete="username"
                spellCheck={false}
                autoCapitalize="none"
                enterKeyHint="next"
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
              />
            </div>

            <div className="form-field">
              <label htmlFor="login-password">密码</label>
              <div className="input-row">
                <input
                  id="login-password"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  className="text-input"
                  style={{ paddingRight: '4.2rem' }}
                  autoComplete="current-password"
                  enterKeyHint="done"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
                <button
                  type="button"
                  className="password-toggle-btn"
                  onClick={() => setShowPassword((v) => !v)}
                  aria-pressed={showPassword}
                >
                  {showPassword ? '隐藏' : '显示'}
                </button>
              </div>
            </div>

            <button
              id="btn-sign-in"
              type="submit"
              className="btn btn-primary btn-full"
              disabled={loading}
            >
              {loading ? '正在验证权限...' : '登录监控平台'}
            </button>
          </form>

          <div className="demo-accounts">
            <p className="demo-accounts-title">快速体验 3 级权限隔离（默认密码 Weibotong@2027）：</p>
            <div className="demo-chip-row">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.username}
                  type="button"
                  className="demo-chip"
                  onClick={() => {
                    setUsername(acc.username);
                    setPassword('Weibotong@2027');
                    setError('');
                  }}
                >
                  {acc.label}
                </button>
              ))}
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
