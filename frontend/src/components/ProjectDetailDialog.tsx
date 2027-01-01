import { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  ExternalLink,
  ShieldAlert,
  Sparkles,
  X,
  XCircle,
} from 'lucide-react';
import { api } from '../api';
import type { ProjectDetailResponse } from '../types';

interface ProjectDetailDialogProps {
  projectId: number | null;
  onClose: () => void;
  onUpdated: () => void;
}

const FEEDBACK_OPTIONS = ['推进中', '等待挂网招标', '预算审批延期', '已通过渠道出货待关单', '客户改信创/已丢单'];

export function ProjectDetailDialog({ projectId, onClose, onUpdated }: ProjectDetailDialogProps) {
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const [detail, setDetail] = useState<ProjectDetailResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [aliasInput, setAliasInput] = useState('');
  const [feedbackStatus, setFeedbackStatus] = useState('推进中');
  const [feedbackNote, setFeedbackNote] = useState('');
  const [showSanitized, setShowSanitized] = useState(false);
  const [toast, setToast] = useState('');

  async function loadDetail(id: number) {
    setLoading(true);
    try {
      const data = await api.projectDetail(id);
      setDetail(data);
      setFeedbackStatus(data.project.sales_feedback_status || '推进中');
      setFeedbackNote(data.project.sales_feedback_note || '');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (projectId !== null) {
      if (!dialog.open) {
        dialog.showModal();
      }
      setToast('');
      setShowSanitized(false);
      loadDetail(projectId);
    } else if (dialog.open) {
      dialog.close();
    }
  }, [projectId]);

  async function handleReviewTender(linkId: number, status: 'confirmed' | 'false_positive') {
    await api.reviewTenderLink(linkId, status);
    if (projectId) await loadDetail(projectId);
    onUpdated();
    setToast(status === 'confirmed' ? '已确认该标讯与本商机关联' : '已标记为误报，后续将不再干扰预警');
  }

  async function handleAddAlias() {
    if (!detail || !aliasInput.trim()) return;
    await api.addAlias(detail.project.customer_id, aliasInput.trim());
    setAliasInput('');
    await loadDetail(detail.project.id);
    setToast('已补充甲方别名，下次同步将自动纳入该别名检索标讯');
  }

  async function handleSaveFeedback() {
    if (!detail) return;
    await api.submitFeedback(detail.project.id, feedbackStatus, feedbackNote);
    await loadDetail(detail.project.id);
    onUpdated();
    setToast('跟进核实状态已保存');
  }

  return (
    <dialog
      ref={dialogRef}
      id="project-detail-dialog"
      className="detail-dialog"
      aria-labelledby="detail-dialog-title"
      onClose={onClose}
    >
      <div className="dialog-head">
        <div>
          <div className="tag-row" style={{ marginBottom: '0.35rem' }}>
            {detail && (
              <>
                <span className="badge badge-brand">{detail.project.stage}</span>
                <span className="badge badge-neutral">{detail.project.crm_project_id}</span>
                {detail.project.has_strong_xinchuang_alert && (
                  <span className="badge badge-danger">🔴 强信创红警</span>
                )}
                {detail.project.has_multi_si_conflict && (
                  <span className="badge badge-warning">⚠️ 多中间商撞单提示</span>
                )}
                {detail.project.eip_suspected_shipped && (
                  <span className="badge badge-warning">🟡 EIP 疑似已出货</span>
                )}
              </>
            )}
          </div>
          <h1 id="detail-dialog-title">
            {detail ? detail.project.project_name : '正在加载商机双轨详情...'}
          </h1>
        </div>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={() => dialogRef.current?.close()}
          aria-label="关闭双轨详情弹窗"
        >
          <X size={16} />
          关闭
        </button>
      </div>

      <div className="dialog-body">
        {toast && (
          <div
            role="status"
            style={{
              padding: '0.6rem 0.9rem',
              marginBottom: '1rem',
              borderRadius: '6px',
              background: '#ecfdf5',
              border: '1px solid #a7f3d0',
              color: '#047857',
              fontSize: '0.85rem',
            }}
          >
            {toast}
          </div>
        )}

        {loading || !detail ? (
          <p style={{ color: 'var(--text-muted)' }}>正在拉取 CRM 跟进、标讯与企查查风控数据...</p>
        ) : (
          <div className="dual-track">
            {/* Left Track: CRM + Followups + AI Cross-Check */}
            <div className="track-section">
              <div className="info-box">
                <h3>
                  <span>CRM 商机核心字段（只读同步）</span>
                  <span style={{ color: 'var(--brand)', fontSize: '0.98rem' }}>
                    ¥{detail.project.estimated_amount.toLocaleString()}
                  </span>
                </h3>
                <div className="meta-grid">
                  <div className="meta-item">
                    <span>甲方单位</span>
                    <strong>{detail.project.customer_name}</strong>
                  </div>
                  <div className="meta-item">
                    <span>中间商（SI/代理）</span>
                    <strong>{detail.project.reseller_name}</strong>
                  </div>
                  <div className="meta-item">
                    <span>销售型号</span>
                    <strong>{detail.project.product_model}</strong>
                  </div>
                  <div className="meta-item">
                    <span>负责业务员 / 行业省市</span>
                    <strong>
                      {detail.project.owner_name} · {detail.project.industry} · {detail.project.province}
                      {detail.project.city ? `/${detail.project.city}` : ''}
                    </strong>
                  </div>
                  <div className="meta-item">
                    <span>进入阶段 / 预计成交日</span>
                    <strong>
                      {detail.project.entered_stage_at || '-'} /{' '}
                      {detail.project.expected_close_date || '未填写'}
                    </strong>
                  </div>
                  <div className="meta-item">
                    <span>最近人工跟进 / 停滞</span>
                    <strong>
                      {detail.project.last_followup_at
                        ? detail.project.last_followup_at.slice(0, 10)
                        : '暂无记录'}{' '}
                      （{detail.project.stagnant_days} 天）
                    </strong>
                  </div>
                </div>
              </div>

              {detail.project.eip_suspected_shipped && detail.project.eip_shipment_note && (
                <div className="info-box warning-box">
                  <h3>
                    <span>🟡 EIP 出货只读核验提示（防误催）</span>
                  </h3>
                  <p style={{ margin: 0, fontSize: '0.86rem' }}>{detail.project.eip_shipment_note}</p>
                </div>
              )}

              {detail.project.has_multi_si_conflict && (
                <div className="info-box warning-box">
                  <h3>
                    <span>⚠️ 同终端多中间商参与提示（仅提醒，不自动拦截）</span>
                  </h3>
                  <p style={{ margin: 0, fontSize: '0.86rem' }}>
                    30 天内同甲方同型号存在其他在途商机：
                    <strong>{detail.project.conflict_project_ids.join('、')}</strong>
                    。请业务员核实采购批次、标段与渠道分工。
                  </p>
                </div>
              )}

              <div
                className={`info-box ${
                  detail.project.ai_cross_check_status === 'xinchuang_blocker' ||
                  detail.project.ai_cross_check_status === 'suspected_loss'
                    ? 'danger-box'
                    : detail.project.ai_cross_check_status === 'external_ahead'
                      ? 'warning-box'
                      : ''
                }`}
              >
                <h3>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem' }}>
                    <Sparkles size={16} />
                    DeepSeek AI 脱敏交叉核验
                  </span>
                  {detail.ai_audit && (
                    <span className="badge badge-success">
                      已脱敏 {detail.ai_audit.replaced_token_count} 处 · 零泄密自检通过
                    </span>
                  )}
                </h3>
                <p style={{ margin: '0 0 0.45rem', fontSize: '0.86rem' }}>
                  <strong>进展摘要：</strong>
                  {detail.project.ai_summary}
                </p>
                <p style={{ margin: '0 0 0.45rem', fontSize: '0.86rem' }}>
                  <strong>标讯 × 跟进核验：</strong>
                  {detail.project.ai_cross_check_detail}
                </p>
                <p style={{ margin: '0 0 0.6rem', fontSize: '0.86rem' }}>
                  <strong>建议动作：</strong>
                  {detail.project.ai_next_action}
                </p>
                <div className="tag-row">
                  {detail.project.ai_risk_tags.map((tag) => (
                    <span key={tag} className="badge badge-neutral">
                      {tag}
                    </span>
                  ))}
                </div>
                {detail.ai_audit && (
                  <div style={{ marginTop: '0.65rem' }}>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => setShowSanitized((v) => !v)}
                    >
                      {showSanitized ? '收起出站脱敏审计原文' : '查看出站脱敏审计原文（验证不外泄）'}
                    </button>
                    {showSanitized && (
                      <pre className="code-preview">{detail.ai_audit.sanitized_prompt_preview}</pre>
                    )}
                  </div>
                )}
              </div>

              <div className="info-box">
                <h3>结构化 CRM 跟进时间轴（共 {detail.followups.length} 条）</h3>
                {detail.followups.length === 0 ? (
                  <p style={{ margin: 0, fontSize: '0.85rem', color: 'var(--text-muted)' }}>
                    系统暂无人工跟进记录（可能存在线下沟通，请在下方快速反馈当前状态）。
                  </p>
                ) : (
                  <div className="timeline">
                    {detail.followups.map((f) => (
                      <div key={f.id} className="timeline-item">
                        <div className="timeline-meta">
                          {f.recorded_at.slice(0, 16).replace('T', ' ')} · {f.author_name}
                        </div>
                        <p className="timeline-content">{f.content}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="info-box">
                <h3>业务员快捷核实反馈（仅记入监控系统，不回写 CRM）</h3>
                <div style={{ display: 'grid', gap: '0.55rem' }}>
                  <select
                    className="select-input"
                    value={feedbackStatus}
                    onChange={(e) => setFeedbackStatus(e.target.value)}
                    aria-label="项目实际核实状态"
                  >
                    {FEEDBACK_OPTIONS.map((opt) => (
                      <option key={opt} value={opt}>
                        {opt}
                      </option>
                    ))}
                  </select>
                  <textarea
                    className="textarea-input"
                    rows={2}
                    placeholder="补充线下沟通结论、挂网时间或核单说明..."
                    value={feedbackNote}
                    onChange={(e) => setFeedbackNote(e.target.value)}
                  />
                  <div>
                    <button type="button" className="btn btn-primary btn-sm" onClick={handleSaveFeedback}>
                      保存核实状态
                    </button>
                  </div>
                </div>
              </div>
            </div>

            {/* Right Track: External Tenders + QCC Reseller Risk + Alias */}
            <div className="track-section">
              <div className="info-box">
                <h3>
                  <span>甲方全周期标讯动态（{detail.tenders.length} 条）</span>
                </h3>
                {detail.tenders.length === 0 ? (
                  <p style={{ margin: 0, fontSize: '0.85rem', color: 'var(--text-muted)' }}>
                    近 30 天未命中公开招投标或采购意向。如甲方常用院系/下属单位名义发标，可在下方补充别名。
                  </p>
                ) : (
                  <div style={{ display: 'grid', gap: '0.75rem' }}>
                    {detail.tenders.map((t) => (
                      <div
                        key={t.tender_id}
                        style={{
                          padding: '0.85rem',
                          borderRadius: '8px',
                          background: '#fff',
                          border: t.is_strong_xinchuang
                            ? '1px solid var(--danger-border)'
                            : '1px solid var(--border-light)',
                        }}
                      >
                        <div className="tag-row" style={{ marginBottom: '0.4rem' }}>
                          <span className="badge badge-brand">{t.notice_type}</span>
                          <span className="badge badge-neutral">匹配分 {t.match_score}</span>
                          {t.deadline_days_left !== null &&
                            t.deadline_days_left !== undefined &&
                            t.deadline_days_left >= 0 && (
                              <span
                                className={`badge ${
                                  t.deadline_days_left <= 3 ? 'badge-danger' : 'badge-warning'
                                }`}
                              >
                                距截标 {t.deadline_days_left} 天
                              </span>
                            )}
                          {t.is_strong_xinchuang && (
                            <span className="badge badge-danger">🔴 强信创红警</span>
                          )}
                          {t.matched_competitors.map((c) => (
                            <span key={c} className="badge badge-warning">
                              竞品：{c}
                            </span>
                          ))}
                        </div>
                        <div style={{ fontWeight: 700, fontSize: '0.88rem', marginBottom: '0.3rem' }}>
                          {t.title}
                        </div>
                        <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: '0.35rem' }}>
                          发布：{t.publish_date}
                          {t.budget_amount ? ` · 预算 ¥${t.budget_amount.toLocaleString()}` : ''}
                          {t.winner_name ? ` · 中标商：${t.winner_name}` : ''} · 来源：{t.source_provider}
                        </div>
                        <p style={{ margin: '0 0 0.55rem', fontSize: '0.83rem', color: 'var(--text-secondary)' }}>
                          {t.content_snippet}
                        </p>
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.4rem' }}>
                          <div style={{ display: 'flex', gap: '0.4rem' }}>
                            {t.link_id && (
                              <>
                                <button
                                  type="button"
                                  className="btn btn-secondary btn-sm"
                                  onClick={() => handleReviewTender(t.link_id!, 'confirmed')}
                                >
                                  <CheckCircle2 size={14} />
                                  {t.review_status === 'confirmed' ? '已确认关联' : '确认关联'}
                                </button>
                                <button
                                  type="button"
                                  className="btn btn-ghost btn-sm"
                                  onClick={() => handleReviewTender(t.link_id!, 'false_positive')}
                                >
                                  <XCircle size={14} />
                                  {t.review_status === 'false_positive' ? '已标误报' : '标为误报'}
                                </button>
                              </>
                            )}
                          </div>
                          {t.source_url && (
                            <a
                              href={t.source_url}
                              target="_blank"
                              rel="noreferrer"
                              style={{
                                display: 'inline-flex',
                                alignItems: 'center',
                                gap: '0.25rem',
                                fontSize: '0.78rem',
                                color: 'var(--brand)',
                                textDecoration: 'none',
                              }}
                            >
                              原始公告 <ExternalLink size={12} />
                            </a>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                <div style={{ marginTop: '0.85rem', paddingTop: '0.75rem', borderTop: '1px solid var(--border-light)' }}>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: '0.4rem' }}>
                    甲方监控别名（用于匹配下属院系/信息中心公告）：
                    {detail.project.customer_aliases.length > 0
                      ? detail.project.customer_aliases.join('、')
                      : '暂无'}
                  </div>
                  <div style={{ display: 'flex', gap: '0.45rem' }}>
                    <input
                      type="text"
                      className="text-input"
                      placeholder="例如：华东示范大学信息中心"
                      value={aliasInput}
                      onChange={(e) => setAliasInput(e.target.value)}
                    />
                    <button type="button" className="btn btn-secondary btn-sm" onClick={handleAddAlias}>
                      添加别名
                    </button>
                  </div>
                </div>
              </div>

              {detail.reseller && (
                <div
                  className={`info-box ${
                    detail.reseller.risk_level === 'red'
                      ? 'danger-box'
                      : detail.reseller.risk_level === 'yellow'
                        ? 'warning-box'
                        : ''
                  }`}
                >
                  <h3>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem' }}>
                      {detail.reseller.risk_level === 'red' ? (
                        <ShieldAlert size={16} />
                      ) : detail.reseller.risk_level === 'yellow' ? (
                        <AlertTriangle size={16} />
                      ) : (
                        <Building2 size={16} />
                      )}
                      中间商企查查风控体检卡
                    </span>
                    <span
                      className={`badge ${
                        detail.reseller.risk_level === 'red'
                          ? 'badge-danger'
                          : detail.reseller.risk_level === 'yellow'
                            ? 'badge-warning'
                            : 'badge-success'
                      }`}
                    >
                      {detail.reseller.risk_level === 'red'
                        ? '红灯高危'
                        : detail.reseller.risk_level === 'yellow'
                          ? '黄灯关注'
                          : '绿灯正常'}
                    </span>
                  </h3>
                  <div style={{ fontSize: '0.84rem', marginBottom: '0.55rem' }}>
                    <strong>{detail.reseller.canonical_name}</strong>
                    <div style={{ color: 'var(--text-muted)', fontSize: '0.78rem' }}>
                      法人：{detail.reseller.legal_person || '-'} · 注册资本：{detail.reseller.reg_capital || '-'} ·
                      CRM 报备/赢单：{detail.reseller.crm_reported_count}/{detail.reseller.crm_won_count}（
                      {detail.reseller.crm_win_rate_pct ?? '-'}%）
                    </div>
                  </div>
                  <p style={{ margin: '0 0 0.6rem', fontSize: '0.84rem' }}>{detail.reseller.risk_summary}</p>
                  {detail.reseller.risk_events.length > 0 && (
                    <div className="timeline">
                      {detail.reseller.risk_events.map((ev) => (
                        <div key={ev.id} className="timeline-item">
                          <div className="timeline-meta">
                            {ev.event_date} · <strong>{ev.category}</strong>
                          </div>
                          <p className="timeline-content">
                            <strong>{ev.title}</strong> — {ev.detail}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                  {detail.reseller.recent_bid_wins.length > 0 && (
                    <div style={{ marginTop: '0.65rem', fontSize: '0.8rem' }}>
                      <strong>近期中标动态：</strong>
                      {detail.reseller.recent_bid_wins.map((w, idx) => (
                        <div key={idx} style={{ color: 'var(--text-secondary)', marginTop: '0.2rem' }}>
                          {w.date} · {w.project}（品牌线索：{w.brand_hint}，¥{w.amount.toLocaleString()}）
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </dialog>
  );
}
