import { useCallback, useEffect, useMemo, useState } from 'react';
import type { EChartsOption } from 'echarts';
import {
  AlertTriangle,
  Building2,
  FolderKanban,
  LayoutDashboard,
  LogOut,
  Radio,
  Settings,
  ShieldAlert,
} from 'lucide-react';
import { api, getStoredToken, setStoredToken } from './api';
import { AdminConsoleView } from './components/AdminConsoleView';
import { EChartsPanel } from './components/EChartsPanel';
import { LoginView } from './components/LoginView';
import { ProjectDetailDialog } from './components/ProjectDetailDialog';
import type {
  DashboardOverview,
  ProjectSummary,
  ResellerItem,
  TenderItem,
  UserInfo,
} from './types';

type NavTab = 'dashboard' | 'projects' | 'tenders' | 'resellers' | 'admin';

export function App() {
  const [user, setUser] = useState<UserInfo | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [activeTab, setActiveTab] = useState<NavTab>('dashboard');

  const [overview, setOverview] = useState<DashboardOverview | null>(null);
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [tenders, setTenders] = useState<TenderItem[]>([]);
  const [resellers, setResellers] = useState<ResellerItem[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<number | null>(null);

  // Filters
  const [projSearch, setProjSearch] = useState('');
  const [projIndustry, setProjIndustry] = useState('');
  const [projHealth, setProjHealth] = useState('');
  const [tenderStage, setTenderStage] = useState('');
  const [onlyXinchuang, setOnlyXinchuang] = useState(false);
  const [includeNoise, setIncludeNoise] = useState(false);
  const [resellerRisk, setResellerRisk] = useState('');

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setAuthChecked(true);
      return;
    }
    api
      .me()
      .then((u) => setUser(u))
      .catch(() => setStoredToken(null))
      .finally(() => setAuthChecked(true));
  }, []);

  const refreshData = useCallback(async () => {
    if (!user) return;
    try {
      const [ov, pr, tn, rs] = await Promise.all([
        api.overview(),
        api.projects({ industry: projIndustry, health: projHealth, search: projSearch }),
        api.tenders({
          notice_type: tenderStage,
          only_xinchuang: onlyXinchuang ? 'true' : '',
          include_noise: includeNoise ? 'true' : '',
        }),
        api.resellers(resellerRisk || undefined),
      ]);
      setOverview(ov);
      setProjects(pr.items);
      setTenders(tn.items);
      setResellers(rs.items);
    } catch (err) {
      if (err instanceof Error && err.message === 'AUTH_EXPIRED') {
        setUser(null);
      }
    }
  }, [user, projIndustry, projHealth, projSearch, tenderStage, onlyXinchuang, includeNoise, resellerRisk]);

  useEffect(() => {
    refreshData();
  }, [refreshData]);

  const provinceChartOption = useMemo<EChartsOption>(() => {
    const rows = overview?.province_distribution || [];
    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { bottom: 0, textStyle: { fontSize: 12 } },
      grid: { left: 48, right: 24, top: 20, bottom: 42 },
      xAxis: { type: 'category', data: rows.map((r) => r.name), axisLabel: { color: '#475569' } },
      yAxis: [
        { type: 'value', name: '金额(万)', axisLabel: { color: '#64748b' } },
        { type: 'value', name: '项目数', minInterval: 1, axisLabel: { color: '#64748b' } },
      ],
      series: [
        {
          name: '预计金额(万)',
          type: 'bar',
          barMaxWidth: 28,
          itemStyle: { color: '#155eef', borderRadius: [4, 4, 0, 0] },
          data: rows.map((r) => Number((r.amount / 10000).toFixed(1))),
        },
        {
          name: '高危预警数',
          type: 'bar',
          yAxisIndex: 1,
          barMaxWidth: 22,
          itemStyle: { color: '#dc2626', borderRadius: [4, 4, 0, 0] },
          data: rows.map((r) => r.critical),
        },
      ],
    };
  }, [overview]);

  const lifecycleChartOption = useMemo<EChartsOption>(() => {
    const rows = overview?.tender_lifecycle || [];
    return {
      tooltip: { trigger: 'axis' },
      grid: { left: 96, right: 28, top: 18, bottom: 26 },
      xAxis: { type: 'value', minInterval: 1, axisLabel: { color: '#64748b' } },
      yAxis: {
        type: 'category',
        data: rows.map((r) => r.stage),
        axisLabel: { color: '#334155', fontWeight: 600 },
      },
      series: [
        {
          name: '命中标讯数',
          type: 'bar',
          barMaxWidth: 22,
          itemStyle: {
            borderRadius: [0, 5, 5, 0],
            color: (params) => {
              const colors = ['#155eef', '#0284c7', '#d97706', '#dc2626', '#64748b'];
              return colors[params.dataIndex % colors.length];
            },
          },
          data: rows.map((r) => r.count),
        },
      ],
    };
  }, [overview]);

  if (!authChecked) {
    return <div style={{ padding: '3rem', textAlign: 'center' }}>正在初始化威博通 S3 客户监控系统...</div>;
  }

  if (!user) {
    return (
      <LoginView
        onSuccess={(u) => {
          setUser(u);
          setActiveTab('dashboard');
        }}
      />
    );
  }

  function handleLogout() {
    setStoredToken(null);
    setUser(null);
    setOverview(null);
  }

  const pageTitles: Record<NavTab, string> = {
    dashboard: 'S3 客户监控驾驶舱',
    projects: 'S3 商机监控列表（双轨详情）',
    tenders: '甲方全周期标讯与竞品情报',
    resellers: '中间商（SI）企查查风控中心',
    admin: '系统规则配置与运维审计台（L1）',
  };

  return (
    <div className="app-layout">
      <aside className="sidebar" aria-label="主导航菜单">
        <div className="sidebar-brand">
          <div className="brand-logo-box" aria-hidden="true">
            Q
          </div>
          <div>
            <div className="sidebar-brand-title">威博通 S3 监控</div>
            <div className="sidebar-brand-sub">QNAP 中国大陆内网版</div>
          </div>
        </div>

        <nav className="nav-list">
          <button
            type="button"
            className={`nav-btn ${activeTab === 'dashboard' ? 'active' : ''}`}
            onClick={() => setActiveTab('dashboard')}
          >
            <LayoutDashboard size={18} /> 监控驾驶舱
          </button>
          <button
            type="button"
            className={`nav-btn ${activeTab === 'projects' ? 'active' : ''}`}
            onClick={() => setActiveTab('projects')}
          >
            <FolderKanban size={18} /> S3 商机监控
          </button>
          <button
            type="button"
            className={`nav-btn ${activeTab === 'tenders' ? 'active' : ''}`}
            onClick={() => setActiveTab('tenders')}
          >
            <Radio size={18} /> 标讯与竞品情报
          </button>
          <button
            type="button"
            className={`nav-btn ${activeTab === 'resellers' ? 'active' : ''}`}
            onClick={() => setActiveTab('resellers')}
          >
            <Building2 size={18} /> 中间商风控中心
          </button>
          {user.role_level === 'L1' && (
            <button
              type="button"
              className={`nav-btn ${activeTab === 'admin' ? 'active' : ''}`}
              onClick={() => setActiveTab('admin')}
            >
              <Settings size={18} /> 规则与运维台
            </button>
          )}
        </nav>

        <div className="sidebar-user">
          <span className="user-role-tag">{user.role_level} 权限</span>
          <div className="sidebar-user-name">{user.display_name}</div>
          <div className="sidebar-user-dept">{user.department_name} · 企微 {user.wecom_userid}</div>
          <button
            type="button"
            className="btn btn-secondary btn-sm btn-full"
            onClick={handleLogout}
          >
            <LogOut size={14} /> 切换账号 / 退出
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-title-group">
            <h1>{pageTitles[activeTab]}</h1>
          </div>
          <div className="topbar-meta">
            {overview && (
              <>
                <span className="badge badge-brand">{overview.scope_label}</span>
                <span className="badge badge-neutral">
                  监控范围：
                  {overview.active_config.include_s2_enabled
                    ? `S3 + ≥¥${(overview.active_config.include_s2_min_amount / 10000).toFixed(0)}万 S2`
                    : '严格仅盯 S3'}
                </span>
                <span className="badge badge-success">
                  EIP防误催：{overview.active_config.eip_verify_enabled ? '开启' : '关闭'}
                </span>
              </>
            )}
          </div>
        </header>

        <main className="content-container">
          {activeTab === 'dashboard' && overview && (
            <>
              <section className="kpi-grid" aria-label="核心监控指标">
                <div className="kpi-card">
                  <div className="kpi-label">在途纳管商机</div>
                  <div className="kpi-value brand">{overview.kpis.total_projects}</div>
                  <div className="kpi-sub">
                    预计总金额 ¥{(overview.kpis.total_amount / 10000).toFixed(1)} 万
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">高危红灯项目</div>
                  <div className="kpi-value danger">{overview.kpis.critical_count}</div>
                  <div className="kpi-sub">
                    含强信创红警 {overview.kpis.xinchuang_count} · 7日内截标 {overview.kpis.urgent_deadline_count}
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">早期采购意向公开</div>
                  <div className="kpi-value brand">{overview.kpis.intent_count}</div>
                  <div className="kpi-sub">提前 1~3 个月锁预算切入选型</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">AI 标讯×跟进异常</div>
                  <div className="kpi-value warning">{overview.kpis.ai_mismatch_count}</div>
                  <div className="kpi-sub">外部抢跑 / 疑似截胡 / 信创阻断</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">中间商红灯风控</div>
                  <div className="kpi-value danger">{overview.kpis.red_reseller_count}</div>
                  <div className="kpi-sub">失信 / 被执行 / 欠税高危账期预警</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">防误判与协同提醒</div>
                  <div className="kpi-value warning">
                    {overview.kpis.conflict_count + overview.kpis.eip_shipped_count}
                  </div>
                  <div className="kpi-sub">
                    多渠道撞单 {overview.kpis.conflict_count} · EIP疑似已出货 {overview.kpis.eip_shipped_count}
                  </div>
                </div>
              </section>

              <div className="grid-2">
                <section className="panel">
                  <div className="panel-header">
                    <div>
                      <h2>省市商机金额与高危预警分布</h2>
                      <div className="panel-sub">采用 ECharts 纯本地渲染（零商业地图授权费）</div>
                    </div>
                  </div>
                  <EChartsPanel option={provinceChartOption} />
                </section>

                <section className="panel">
                  <div className="panel-header">
                    <div>
                      <h2>甲方关联标讯五阶段分布</h2>
                      <div className="panel-sub">采购意向 → 招标 → 更正 → 中标 → 废标全周期追踪</div>
                    </div>
                  </div>
                  <EChartsPanel option={lifecycleChartOption} />
                </section>
              </div>

              <section className="panel">
                <div className="panel-header">
                  <div>
                    <h2>优先核查与高危预警队列</h2>
                    <div className="panel-sub">点击任一项进入“CRM 跟进 × 外部标讯/风控”双轨详情核验</div>
                  </div>
                </div>
                <div className="alert-list">
                  {overview.priority_alerts.map((p) => (
                    <div key={p.id} className="alert-row-card">
                      <div style={{ flex: 1 }}>
                        <div className="tag-row" style={{ marginBottom: '0.35rem' }}>
                          <span
                            className={`badge ${
                              p.health_status === 'critical'
                                ? 'badge-danger'
                                : p.health_status === 'warning'
                                  ? 'badge-warning'
                                  : 'badge-success'
                            }`}
                          >
                            {p.health_status === 'critical'
                              ? '高危处理'
                              : p.health_status === 'warning'
                                ? '需核查'
                                : '正常'}
                          </span>
                          <span className="badge badge-neutral">
                            {p.stage} · {p.industry} · {p.province}
                          </span>
                          {p.has_strong_xinchuang_alert && (
                            <span className="badge badge-danger">🔴 强信创红警</span>
                          )}
                          {p.eip_suspected_shipped && (
                            <span className="badge badge-warning">🟡 EIP疑似已出货</span>
                          )}
                          {p.has_multi_si_conflict && (
                            <span className="badge badge-warning">⚠️ 多中间商撞单</span>
                          )}
                          {p.nearest_deadline_days !== null &&
                            p.nearest_deadline_days !== undefined &&
                            p.nearest_deadline_days <= 7 && (
                              <span className="badge badge-danger">距截标 {p.nearest_deadline_days} 天</span>
                            )}
                        </div>
                        <div style={{ fontWeight: 700, fontSize: '0.93rem' }}>
                          {p.customer_name} — {p.project_name}
                        </div>
                        <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', marginTop: '0.25rem' }}>
                          负责人：{p.owner_name} · 型号：{p.product_model} · ¥{p.estimated_amount.toLocaleString()} ·
                          中间商：{p.reseller_name}
                        </div>
                        {p.ai_cross_check_detail && (
                          <div style={{ fontSize: '0.82rem', color: 'var(--text-primary)', marginTop: '0.3rem' }}>
                            <strong>AI 核验：</strong>
                            {p.ai_cross_check_detail}
                          </div>
                        )}
                      </div>
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={() => setSelectedProjectId(p.id)}
                      >
                        查看双轨详情
                      </button>
                    </div>
                  ))}
                </div>
              </section>
            </>
          )}

          {activeTab === 'projects' && (
            <section className="panel">
              <div className="filter-bar">
                <input
                  type="search"
                  className="text-input"
                  placeholder="搜索甲方、中间商、项目名、型号或业务员..."
                  value={projSearch}
                  onChange={(e) => setProjSearch(e.target.value)}
                  aria-label="搜索商机"
                />
                <select
                  className="select-input"
                  value={projIndustry}
                  onChange={(e) => setProjIndustry(e.target.value)}
                  aria-label="按行业筛选"
                >
                  <option value="">全部行业</option>
                  <option value="教育">教育</option>
                  <option value="医疗">医疗</option>
                  <option value="政府">政府</option>
                  <option value="企业">企业</option>
                </select>
                <select
                  className="select-input"
                  value={projHealth}
                  onChange={(e) => setProjHealth(e.target.value)}
                  aria-label="按风险等级筛选"
                >
                  <option value="">全部状态</option>
                  <option value="critical">高危红灯</option>
                  <option value="warning">黄灯关注</option>
                  <option value="normal">绿灯正常</option>
                </select>
                <span style={{ fontSize: '0.82rem', color: 'var(--text-muted)', marginLeft: 'auto' }}>
                  当前权限可见 {projects.length} 个项目
                </span>
              </div>

              <div className="table-wrapper" tabIndex={0} role="region" aria-label="S3 商机监控表">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>甲方与项目</th>
                      <th>阶段/型号/金额</th>
                      <th>中间商与风控</th>
                      <th>负责人与停滞</th>
                      <th>外部标讯与 AI 核验</th>
                      <th>操作</th>
                    </tr>
                  </thead>
                  <tbody>
                    {projects.map((p) => (
                      <tr key={p.id}>
                        <th>
                          <div>{p.customer_name}</div>
                          <div style={{ fontWeight: 400, fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                            {p.project_name}
                          </div>
                        </th>
                        <td data-label="阶段与金额">
                          <div>
                            <span className="badge badge-brand">{p.stage}</span> {p.product_model}
                          </div>
                          <div style={{ fontWeight: 700, marginTop: '0.2rem' }}>
                            ¥{p.estimated_amount.toLocaleString()}
                          </div>
                          <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)' }}>
                            {p.industry} · {p.province}
                          </div>
                        </td>
                        <td data-label="中间商">
                          <div>{p.reseller_name}</div>
                          <span
                            className={`badge ${
                              p.reseller_risk_level === 'red'
                                ? 'badge-danger'
                                : p.reseller_risk_level === 'yellow'
                                  ? 'badge-warning'
                                  : 'badge-success'
                            }`}
                            style={{ marginTop: '0.25rem' }}
                          >
                            {p.reseller_risk_level === 'red'
                              ? '红灯高危'
                              : p.reseller_risk_level === 'yellow'
                                ? '黄灯关注'
                                : '绿灯正常'}
                          </span>
                        </td>
                        <td data-label="负责人与停滞">
                          <div>{p.owner_name}</div>
                          <div
                            style={{
                              fontSize: '0.78rem',
                              color: p.stagnant_days >= 14 ? 'var(--warning)' : 'var(--text-muted)',
                            }}
                          >
                            停滞 {p.stagnant_days} 天
                          </div>
                          {p.sales_feedback_status && (
                            <span className="badge badge-neutral" style={{ marginTop: '0.2rem' }}>
                              反馈：{p.sales_feedback_status}
                            </span>
                          )}
                        </td>
                        <td data-label="标讯与AI核验">
                          <div className="tag-row">
                            <span className="badge badge-neutral">标讯 {p.linked_tender_count}</span>
                            {p.has_strong_xinchuang_alert && (
                              <span className="badge badge-danger">🔴 强信创红警</span>
                            )}
                            {p.eip_suspected_shipped && (
                              <span className="badge badge-warning">🟡 疑似已出货</span>
                            )}
                            {p.has_multi_si_conflict && (
                              <span className="badge badge-warning">⚠️ 撞单提示</span>
                            )}
                          </div>
                          <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', marginTop: '0.28rem' }}>
                            {p.ai_risk_tags.join(' · ') || '无明显异常'}
                          </div>
                        </td>
                        <td data-label="操作">
                          <button
                            type="button"
                            className="btn btn-primary btn-sm"
                            onClick={() => setSelectedProjectId(p.id)}
                          >
                            双轨详情
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          {activeTab === 'tenders' && (
            <section className="panel">
              <div className="filter-bar">
                <select
                  className="select-input"
                  value={tenderStage}
                  onChange={(e) => setTenderStage(e.target.value)}
                  aria-label="按公告阶段筛选"
                >
                  <option value="">全部公告阶段</option>
                  <option value="采购意向公开">采购意向公开（提前1~3月）</option>
                  <option value="招标公告">招标公告</option>
                  <option value="更正延期">更正延期</option>
                  <option value="中标结果">中标结果</option>
                  <option value="废标公告">废标公告</option>
                </select>
                <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.86rem' }}>
                  <input
                    type="checkbox"
                    checked={onlyXinchuang}
                    onChange={(e) => setOnlyXinchuang(e.target.checked)}
                  />
                  仅看强信创红警
                </label>
                {user.role_level === 'L1' && (
                  <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.86rem' }}>
                    <input
                      type="checkbox"
                      checked={includeNoise}
                      onChange={(e) => setIncludeNoise(e.target.checked)}
                    />
                    显示已自动降噪伪机会（如纯软件年维保）
                  </label>
                )}
              </div>

              <div className="table-wrapper" tabIndex={0} role="region" aria-label="标讯与竞品情报表">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>公告标题与甲方</th>
                      <th>阶段/日期/预算</th>
                      <th>评分与关键词拆解</th>
                      <th>关联 S3 项目</th>
                      <th>审核状态</th>
                    </tr>
                  </thead>
                  <tbody>
                    {tenders.map((t) => (
                      <tr key={`${t.tender_id}-${t.link_id ?? 'noise'}`}>
                        <th>
                          <div>{t.title}</div>
                          <div style={{ fontWeight: 400, fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                            采购人：{t.purchaser_name}
                            {t.winner_name ? ` · 中标商：${t.winner_name}` : ''}
                          </div>
                        </th>
                        <td data-label="阶段与预算">
                          <span className="badge badge-brand">{t.notice_type}</span>
                          <div style={{ fontSize: '0.8rem', marginTop: '0.25rem' }}>
                            发布：{t.publish_date}
                          </div>
                          {t.budget_amount && (
                            <div style={{ fontWeight: 700, fontSize: '0.82rem' }}>
                              ¥{t.budget_amount.toLocaleString()}
                            </div>
                          )}
                        </td>
                        <td data-label="评分拆解">
                          <div className="tag-row" style={{ marginBottom: '0.25rem' }}>
                            <span className="badge badge-neutral">总分 {t.match_score}</span>
                            {t.is_strong_xinchuang && (
                              <span className="badge badge-danger">🔴 强信创红警</span>
                            )}
                            {t.is_noise_filtered && (
                              <span className="badge badge-neutral">已降噪过滤</span>
                            )}
                            {t.matched_competitors.map((c) => (
                              <span key={c} className="badge badge-warning">
                                竞品：{c}
                              </span>
                            ))}
                          </div>
                          <div style={{ fontSize: '0.76rem', color: 'var(--text-secondary)' }}>
                            {t.is_noise_filtered ? t.noise_reason : t.score_breakdown.join(' / ')}
                          </div>
                        </td>
                        <td data-label="关联项目">
                          <div>{t.project_name}</div>
                          <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                            负责人：{t.owner_name}
                          </div>
                        </td>
                        <td data-label="审核">
                          {t.project_id ? (
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              onClick={() => setSelectedProjectId(t.project_id!)}
                            >
                              进入项目核验
                            </button>
                          ) : (
                            <span className="badge badge-neutral">自动拦截</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          {activeTab === 'resellers' && (
            <div>
              <div className="filter-bar">
                <select
                  className="select-input"
                  value={resellerRisk}
                  onChange={(e) => setResellerRisk(e.target.value)}
                  aria-label="按风控红黄绿灯筛选"
                >
                  <option value="">全部风控等级</option>
                  <option value="red">红灯高危（失信/被执行/欠税）</option>
                  <option value="yellow">黄灯关注（涉诉/经营异常）</option>
                  <option value="green">绿灯正常</option>
                </select>
                <span style={{ fontSize: '0.82rem', color: 'var(--text-muted)' }}>
                  企业基础信息启用 180 天本地缓存，控制企查查 API 成本
                </span>
              </div>

              <div className="reseller-grid">
                {resellers.map((r) => (
                  <article key={r.id} className="reseller-card">
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '0.5rem' }}>
                      <div>
                        <h3 style={{ margin: 0, fontSize: '0.98rem' }}>{r.canonical_name}</h3>
                        <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
                          信用代码：{r.credit_code || '-'} · 法人：{r.legal_person || '-'}
                        </div>
                      </div>
                      <span
                        className={`badge ${
                          r.risk_level === 'red'
                            ? 'badge-danger'
                            : r.risk_level === 'yellow'
                              ? 'badge-warning'
                              : 'badge-success'
                        }`}
                      >
                        {r.risk_level === 'red' ? (
                          <>
                            <ShieldAlert size={13} /> 红灯高危
                          </>
                        ) : r.risk_level === 'yellow' ? (
                          <>
                            <AlertTriangle size={13} /> 黄灯关注
                          </>
                        ) : (
                          '绿灯正常'
                        )}
                      </span>
                    </div>

                    <div className="tag-row">
                      <span className="badge badge-brand">
                        在途 S3：{r.active_s3_count} 项（¥{((r.active_s3_amount || 0) / 10000).toFixed(1)}万）
                      </span>
                      <span className="badge badge-neutral">
                        CRM 报备赢单率：{r.crm_won_count}/{r.crm_reported_count}（{r.crm_win_rate_pct ?? '-'}%）
                      </span>
                      {r.low_win_rate_warning && (
                        <span className="badge badge-warning">低赢单率参考(&lt;5%)</span>
                      )}
                    </div>

                    <p style={{ margin: 0, fontSize: '0.84rem', color: 'var(--text-secondary)' }}>
                      {r.risk_summary}
                    </p>

                    {r.risk_events.length > 0 && (
                      <div className="timeline">
                        {r.risk_events.map((ev) => (
                          <div key={ev.id} className="timeline-item">
                            <div className="timeline-meta">
                              {ev.event_date} · <strong>{ev.category}</strong>
                            </div>
                            <p className="timeline-content">{ev.title}</p>
                          </div>
                        ))}
                      </div>
                    )}

                    {r.recent_bid_wins.length > 0 && (
                      <div style={{ fontSize: '0.8rem', borderTop: '1px solid var(--border-light)', paddingTop: '0.6rem' }}>
                        <strong>历史中标动态：</strong>
                        {r.recent_bid_wins.map((w, idx) => (
                          <div key={idx} style={{ color: 'var(--text-secondary)', marginTop: '0.2rem' }}>
                            {w.date} · {w.project}（品牌：{w.brand_hint}）
                          </div>
                        ))}
                      </div>
                    )}
                  </article>
                ))}
              </div>
            </div>
          )}

          {activeTab === 'admin' && user.role_level === 'L1' && (
            <AdminConsoleView onConfigChanged={refreshData} />
          )}
        </main>
      </div>

      <ProjectDetailDialog
        projectId={selectedProjectId}
        onClose={() => setSelectedProjectId(null)}
        onUpdated={refreshData}
      />
    </div>
  );
}

export default App;
