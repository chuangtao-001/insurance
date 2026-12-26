import {
  ArrowLeftOutlined,
  CheckCircleOutlined,
  CustomerServiceOutlined,
  FileProtectOutlined,
  SafetyCertificateOutlined,
  TransactionOutlined,
} from '@ant-design/icons';
import { Alert, Button, Descriptions, Drawer, Empty, Popconfirm, Spin, Tabs, Tag } from 'antd';
import { useCallback, useEffect, useState } from 'react';

import { ApiError, cancelOrder, listOrders, listPolicies } from './api';
import { formatCategoryLabel } from './categoryLabels';
import type { AuthSession, InsuranceOrder, Policy } from './types';

interface PoliciesPageProps {
  session: AuthSession;
  onBack: () => void;
  onSessionExpired: () => void;
  onConsult: () => void;
}

type PolicyFilter = 'all' | 'active' | 'pending' | 'expired' | 'terminated';

const POLICY_FILTERS: Array<{ value: PolicyFilter; label: string }> = [
  { value: 'all', label: '全部保单' },
  { value: 'active', label: '生效中' },
  { value: 'pending', label: '待生效' },
  { value: 'expired', label: '已过期' },
  { value: 'terminated', label: '已终止' },
];

const POLICY_STATUS_LABELS: Record<string, string> = {
  active: '生效中',
  pending: '待生效',
  expired: '已过期',
  terminated: '已终止',
};

const ORDER_STATUS_LABELS: Record<string, string> = {
  pending_payment: '待支付',
  pending_policy: '出单中',
  paid: '已支付',
  completed: '已完成',
  cancelled: '已取消',
};

const PAYMENT_METHOD_LABELS: Record<string, string> = {
  mock_wechat: '微信支付（模拟）',
  mock_alipay: '支付宝（模拟）',
  mock_balance: '余额支付（模拟）',
};

const COVERAGE_SNAPSHOT_LABELS: Record<string, string> = {
  category: '险种',
  coverage_amount: '保障额度',
  annual_limit: '年度限额',
  deductible: '免赔额',
  critical_illness_limit: '重疾保额',
  medium_illness_limit: '中症保额',
  minor_illness_limit: '轻症保额',
  accidental_death_limit: '意外身故/伤残保额',
  accidental_medical_limit: '意外医疗保额',
  death_benefit: '身故保险金',
};

function formatMoney(value: number | string | null | undefined): string {
  const amount = Number(value);
  if (!Number.isFinite(amount)) return value ? String(value) : '—';
  return amount.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function formatDate(value: string | null | undefined): string {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value.slice(0, 10);
  return date.toLocaleDateString('zh-CN');
}

function formatDateTime(value: string | null | undefined): string {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString('zh-CN', { hour12: false });
}

function statusTagColor(status: string): string {
  if (status === 'active' || status === 'completed' || status === 'paid') return 'green';
  if (status === 'pending' || status === 'pending_payment' || status === 'pending_policy') return 'gold';
  if (status === 'cancelled' || status === 'terminated' || status === 'rejected') return 'default';
  if (status === 'expired') return 'red';
  return 'blue';
}

function beneficiaryText(beneficiary: Record<string, unknown> | null): string {
  if (!beneficiary) return '—';
  const type = typeof beneficiary.type === 'string' ? beneficiary.type : '';
  const name = typeof beneficiary.name === 'string' ? beneficiary.name : '';
  if (!type && !name) return '—';
  return name ? `${type}：${name}` : type || '—';
}

export function PoliciesPage({
  session,
  onBack,
  onSessionExpired,
  onConsult,
}: PoliciesPageProps) {
  const userId = session.user.id;
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [orders, setOrders] = useState<InsuranceOrder[]>([]);
  const [policyFilter, setPolicyFilter] = useState<PolicyFilter>('all');
  const [loadingPolicies, setLoadingPolicies] = useState(true);
  const [loadingOrders, setLoadingOrders] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activePolicy, setActivePolicy] = useState<Policy | null>(null);
  const [cancellingId, setCancellingId] = useState<string | null>(null);

  const handleError = useCallback(
    (reason: unknown, fallback: string) => {
      if (reason instanceof ApiError && reason.status === 401) {
        onSessionExpired();
        return;
      }
      setError(reason instanceof Error ? reason.message : fallback);
    },
    [onSessionExpired],
  );

  const loadPolicies = useCallback(
    async (filter: PolicyFilter) => {
      setLoadingPolicies(true);
      setError(null);
      try {
        const items = await listPolicies(userId, filter);
        setPolicies(items);
      } catch (reason) {
        handleError(reason, '保单加载失败');
      } finally {
        setLoadingPolicies(false);
      }
    },
    [handleError, userId],
  );

  const loadOrders = useCallback(async () => {
    setLoadingOrders(true);
    try {
      setOrders(await listOrders(userId));
    } catch (reason) {
      handleError(reason, '投保订单加载失败');
    } finally {
      setLoadingOrders(false);
    }
  }, [handleError, userId]);

  useEffect(() => {
    void loadPolicies(policyFilter);
  }, [loadPolicies, policyFilter]);

  useEffect(() => {
    void loadOrders();
  }, [loadOrders]);

  async function handleCancelOrder(orderId: string) {
    setCancellingId(orderId);
    setError(null);
    try {
      const updated = await cancelOrder(userId, orderId);
      setOrders((current) =>
        current.map((order) => (order.id === updated.id ? updated : order)),
      );
    } catch (reason) {
      handleError(reason, '取消订单失败');
    } finally {
      setCancellingId(null);
    }
  }

  const displayName = session.user.displayName || session.user.username;

  const policyPanel = (
    <div className="policies-panel">
      <div className="policies-filter">
        {POLICY_FILTERS.map((filter) => (
          <Button
            key={filter.value}
            type={policyFilter === filter.value ? 'primary' : 'default'}
            size="small"
            onClick={() => setPolicyFilter(filter.value)}
          >
            {filter.label}
          </Button>
        ))}
      </div>
      {loadingPolicies ? (
        <div className="policies-loading"><Spin /></div>
      ) : policies.length === 0 ? (
        <Empty description="暂无符合条件的保单，去智能顾问生成方案并完成投保吧">
          <Button type="primary" icon={<CustomerServiceOutlined />} onClick={onConsult}>
            咨询智能顾问
          </Button>
        </Empty>
      ) : (
        <div className="policies-grid">
          {policies.map((policy) => (
            <article className="my-policy-card" key={policy.id}>
              <div className="my-policy-card__top">
                <div>
                  <strong>{policy.product?.name || '保险产品'}</strong>
                  <span>{policy.policy_number}</span>
                </div>
                <Tag color={statusTagColor(policy.status)}>
                  {POLICY_STATUS_LABELS[policy.status] || policy.status}
                </Tag>
              </div>
              <dl>
                <div>
                  <dt>险种</dt>
                  <dd>{formatCategoryLabel(policy.product?.category || 'medical')}</dd>
                </div>
                <div>
                  <dt>被保人</dt>
                  <dd>{policy.insured_name || '—'}</dd>
                </div>
                <div>
                  <dt>保障额度</dt>
                  <dd>¥{formatMoney(policy.coverage_amount)}</dd>
                </div>
                <div>
                  <dt>年缴保费</dt>
                  <dd>¥{formatMoney(policy.premium_amount)}</dd>
                </div>
                <div>
                  <dt>保障期间</dt>
                  <dd>{formatDate(policy.effective_at)} 至 {formatDate(policy.expires_at)}</dd>
                </div>
              </dl>
              <Button size="small" onClick={() => setActivePolicy(policy)}>
                查看保单详情
              </Button>
            </article>
          ))}
        </div>
      )}
    </div>
  );

  const orderPanel = (
    <div className="policies-panel">
      {loadingOrders ? (
        <div className="policies-loading"><Spin /></div>
      ) : orders.length === 0 ? (
        <Empty description="暂无投保订单" />
      ) : (
        <div className="order-list">
          {orders.map((order) => {
            const productNames = (order.items || [])
              .map((entry) => entry.product_name)
              .filter(Boolean)
              .join('、');
            const cancellable = order.status === 'pending_payment';
            return (
              <article className="order-card" key={order.id}>
                <div className="order-card__top">
                  <div>
                    <strong>{productNames || '保险产品'}</strong>
                    <span>订单号：{order.order_number}</span>
                  </div>
                  <Tag color={statusTagColor(order.status)}>
                    {ORDER_STATUS_LABELS[order.status] || order.status}
                  </Tag>
                </div>
                <dl>
                  <div>
                    <dt>订单金额</dt>
                    <dd>¥{formatMoney(order.total_premium)}</dd>
                  </div>
                  <div>
                    <dt>支付方式</dt>
                    <dd>{order.payment_method ? PAYMENT_METHOD_LABELS[order.payment_method] || order.payment_method : '—'}</dd>
                  </div>
                  <div>
                    <dt>创建时间</dt>
                    <dd>{formatDateTime(order.created_at)}</dd>
                  </div>
                  <div>
                    <dt>支付时间</dt>
                    <dd>{formatDateTime(order.paid_at)}</dd>
                  </div>
                  {order.payment_txn_no ? (
                    <div>
                      <dt>支付流水号</dt>
                      <dd>{order.payment_txn_no}</dd>
                    </div>
                  ) : null}
                  {(order.policy_ids ?? []).length > 0 ? (
                    <div>
                      <dt>已签发保单</dt>
                      <dd>{order.policy_ids?.length} 张</dd>
                    </div>
                  ) : null}
                </dl>
                {cancellable ? (
                  <Popconfirm
                    title="取消订单"
                    description="取消后该订单不可恢复，需要重新发起投保。"
                    okText="确认取消"
                    cancelText="再想想"
                    onConfirm={() => void handleCancelOrder(order.id)}
                  >
                    <Button danger size="small" loading={cancellingId === order.id}>
                      取消订单
                    </Button>
                  </Popconfirm>
                ) : null}
              </article>
            );
          })}
        </div>
      )}
    </div>
  );

  const coverageEntries = Object.entries(activePolicy?.coverage_snapshot ?? {});

  return (
    <div className="policies-page">
      <header className="advisor-header">
        <div className="brand">
          <span className="brand__mark"><SafetyCertificateOutlined /></span>
          <span><strong>乐享保</strong><small>我的保障</small></span>
        </div>
        <div>
          <Button icon={<CustomerServiceOutlined />} onClick={onConsult}>智能顾问</Button>
          <span className="user-chip">
            <span className="user-avatar" aria-hidden="true">{displayName.slice(0, 1)}</span>
            <span className="user-name">{displayName}</span>
          </span>
          <Button icon={<ArrowLeftOutlined />} onClick={onBack}>返回商城</Button>
        </div>
      </header>

      <main className="policies-shell">
        <section className="policies-summary">
          <div>
            <span className="section-eyebrow">我的保障</span>
            <h1>保单与投保订单</h1>
            <p>查看已生效的电子保单、保障责任快照以及历史投保支付记录。</p>
          </div>
          <div className="policies-summary__stats">
            <div>
              <FileProtectOutlined />
              <strong>{policies.filter((policy) => policy.status === 'active').length}</strong>
              <span>生效中保单</span>
            </div>
            <div>
              <TransactionOutlined />
              <strong>{orders.filter((order) => order.status === 'completed').length}</strong>
              <span>已完成投保</span>
            </div>
          </div>
        </section>

        {error ? <Alert showIcon type="error" message={error} /> : null}

        <section className="policies-content">
          <Tabs
            defaultActiveKey="policies"
            items={[
              {
                key: 'policies',
                label: (
                  <span>
                    <FileProtectOutlined /> 我的保单
                  </span>
                ),
                children: policyPanel,
              },
              {
                key: 'orders',
                label: (
                  <span>
                    <TransactionOutlined /> 投保订单
                  </span>
                ),
                children: orderPanel,
              },
            ]}
          />
        </section>
      </main>

      <Drawer
        open={activePolicy !== null}
        width={640}
        title="保单详情"
        onClose={() => setActivePolicy(null)}
      >
        {activePolicy ? (
          <div className="policy-detail">
            <div className="policy-detail__hero">
              <span><CheckCircleOutlined /></span>
              <div>
                <strong>{activePolicy.product?.name || '保险产品'}</strong>
                <small>保单号：{activePolicy.policy_number}</small>
              </div>
              <Tag color={statusTagColor(activePolicy.status)}>
                {POLICY_STATUS_LABELS[activePolicy.status] || activePolicy.status}
              </Tag>
            </div>
            <Descriptions column={2} size="small" bordered>
              <Descriptions.Item label="投保单号" span={2}>
                {activePolicy.application_no || '—'}
              </Descriptions.Item>
              <Descriptions.Item label="投保人">{activePolicy.holder_name || '—'}</Descriptions.Item>
              <Descriptions.Item label="被保人">{activePolicy.insured_name || '—'}</Descriptions.Item>
              <Descriptions.Item label="证件号（脱敏）">
                {activePolicy.insured_id_no_masked || '—'}
              </Descriptions.Item>
              <Descriptions.Item label="联系电话">{activePolicy.insured_phone || '—'}</Descriptions.Item>
              <Descriptions.Item label="生效时间">{formatDate(activePolicy.effective_at)}</Descriptions.Item>
              <Descriptions.Item label="到期时间">{formatDate(activePolicy.expires_at)}</Descriptions.Item>
              <Descriptions.Item label="保障额度">
                ¥{formatMoney(activePolicy.coverage_amount)}
              </Descriptions.Item>
              <Descriptions.Item label="年缴保费">
                ¥{formatMoney(activePolicy.premium_amount)}
              </Descriptions.Item>
              <Descriptions.Item label="缴费频率">
                {activePolicy.payment_frequency === 'annual' ? '年缴' : activePolicy.payment_frequency || '—'}
              </Descriptions.Item>
              <Descriptions.Item label="受益人">
                {beneficiaryText(activePolicy.beneficiary)}
              </Descriptions.Item>
              <Descriptions.Item label="承保公司" span={2}>
                {activePolicy.product?.insurer || '—'}
              </Descriptions.Item>
              <Descriptions.Item label="投保时间" span={2}>
                {formatDateTime(activePolicy.paid_at || activePolicy.created_at)}
              </Descriptions.Item>
            </Descriptions>

            <h4 className="policy-detail__title">保障责任快照</h4>
            {coverageEntries.length ? (
              <dl className="policy-detail__snapshot">
                {coverageEntries.map(([key, value]) => (
                  <div key={key}>
                    <dt>{COVERAGE_SNAPSHOT_LABELS[key] || key}</dt>
                    <dd>
                      {key === 'category' && typeof value === 'string'
                        ? formatCategoryLabel(value)
                        : typeof value === 'number' && key !== 'deductible'
                          ? `¥${formatMoney(value)}`
                          : typeof value === 'number'
                            ? `¥${formatMoney(value)}`
                            : String(value ?? '—')}
                    </dd>
                  </div>
                ))}
              </dl>
            ) : (
              <p className="policy-detail__empty">暂无保障责任快照</p>
            )}
          </div>
        ) : null}
      </Drawer>
    </div>
  );
}
