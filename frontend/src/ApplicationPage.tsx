import {
  ArrowLeftOutlined,
  CheckCircleOutlined,
  FileTextOutlined,
  HeartOutlined,
  IdcardOutlined,
  PayCircleOutlined,
  SafetyCertificateOutlined,
} from '@ant-design/icons';
import {
  Alert,
  Button,
  Checkbox,
  Descriptions,
  Input,
  Radio,
  Result,
  Select,
  Spin,
  Steps,
} from 'antd';
import { useEffect, useMemo, useRef, useState } from 'react';

import {
  ApiError,
  createOrder,
  getCurrentInsurancePlan,
  getInsurancePlan,
  payOrder,
} from './api';
import { formatCategoryLabel } from './categoryLabels';
import type {
  AuthSession,
  InsuranceCategory,
  InsuranceOrder,
  InsurancePlan,
  InsurancePlanItem,
  PayOrderResult,
} from './types';

interface ApplicationPageProps {
  session: AuthSession;
  onBack: () => void;
  onSessionExpired: () => void;
  onViewPolicies: () => void;
}

const APPLICATION_STEPS = [
  { title: '保费试算', icon: <PayCircleOutlined /> },
  { title: '客户告知', icon: <FileTextOutlined /> },
  { title: '健康告知', icon: <HeartOutlined /> },
  { title: '保单信息', icon: <IdcardOutlined /> },
  { title: '确认支付', icon: <CheckCircleOutlined /> },
];

const COVERAGE_OPTIONS: Record<InsuranceCategory, number[]> = {
  medical: [1000000, 2000000, 3000000],
  critical_illness: [300000, 500000, 1000000],
  accident: [300000, 500000, 1000000],
  life: [500000, 1000000, 2000000],
};

const HEALTH_QUESTIONS = [
  { key: 'hospitalized', label: '被保人近 2 年内是否曾住院治疗或接受手术？' },
  { key: 'chronic', label: '被保人是否患有高血压、糖尿病、恶性肿瘤等慢性或重大疾病？' },
  { key: 'claim_history', label: '被保人是否曾因重大疾病或残疾申请过保险理赔？' },
];

const PAYMENT_METHODS = [
  { value: 'mock_wechat', label: '微信支付（模拟）' },
  { value: 'mock_alipay', label: '支付宝（模拟）' },
  { value: 'mock_balance', label: '余额支付（模拟）' },
];

function createIdempotencyKey(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `apply-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function defaultCoverageFor(category: InsuranceCategory): number {
  if (category === 'medical') return 1000000;
  return 500000;
}

function toNumber(value: number | string | null | undefined, fallback = 0): number {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : fallback;
}

function formatMoney(value: number | string | null | undefined): string {
  const amount = toNumber(value, 0);
  return amount.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function formatDate(value: string | null | undefined): string {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value.slice(0, 10);
  return date.toLocaleDateString('zh-CN');
}

export function ApplicationPage({
  session,
  onBack,
  onSessionExpired,
  onViewPolicies,
}: ApplicationPageProps) {
  const params = new URLSearchParams(window.location.search);
  const planId = params.get('plan_id');
  const itemId = params.get('item_id');
  const userId = session.user.id;

  const [plan, setPlan] = useState<InsurancePlan | null>(null);
  const [item, setItem] = useState<InsurancePlanItem | null>(null);
  const [loadingPlan, setLoadingPlan] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [currentStep, setCurrentStep] = useState(0);
  const [agreed, setAgreed] = useState(false);
  const [healthAnswers, setHealthAnswers] = useState<Record<string, 'yes' | 'no'>>({});
  const [holderName, setHolderName] = useState('');
  const [insuredName, setInsuredName] = useState('');
  const [insuredIdNo, setInsuredIdNo] = useState('');
  const [insuredPhone, setInsuredPhone] = useState('');
  const [beneficiaryType, setBeneficiaryType] = useState<'法定受益人' | '指定受益人'>('法定受益人');
  const [beneficiaryName, setBeneficiaryName] = useState('');
  const [coverageAmount, setCoverageAmount] = useState(500000);
  const [paymentMethod, setPaymentMethod] = useState('mock_wechat');

  const [order, setOrder] = useState<InsuranceOrder | null>(null);
  const [payResult, setPayResult] = useState<PayOrderResult | null>(null);
  const [paying, setPaying] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const idempotencyKeyRef = useRef<string>(createIdempotencyKey());

  useEffect(() => {
    let ignore = false;
    async function loadPlan() {
      setLoadingPlan(true);
      setLoadError(null);
      try {
        const loaded = planId
          ? await getInsurancePlan(userId, planId)
          : await getCurrentInsurancePlan(userId);
        if (ignore) return;
        setPlan(loaded);
        const targetItem = itemId
          ? loaded.items.find((entry) => entry.id === itemId)
          : loaded.items.find((entry) => entry.status !== 'insured') ?? loaded.items[0];
        if (!targetItem) {
          setLoadError('未找到对应的方案项，请返回智能顾问重新选择产品。');
          return;
        }
        setItem(targetItem);
        setCoverageAmount(defaultCoverageFor(targetItem.category));
        const profile = loaded.insured_profile ?? {};
        const profileName = typeof profile.name === 'string' ? profile.name : '';
        const defaultName = profileName || session.user.displayName || session.user.username;
        setHolderName(defaultName);
        setInsuredName(defaultName);
        const profilePhone = typeof profile.phone === 'string' ? profile.phone : '';
        if (profilePhone) setInsuredPhone(profilePhone);
      } catch (reason) {
        if (ignore) return;
        if (reason instanceof ApiError && reason.status === 401) {
          onSessionExpired();
          return;
        }
        if (reason instanceof ApiError && reason.status === 404) {
          setLoadError('当前没有待投保的保险方案。请先在智能顾问中生成方案并确认保存，再从方案卡片点击“去投保”。');
          return;
        }
        setLoadError(reason instanceof Error ? reason.message : '投保信息加载失败');
      } finally {
        if (!ignore) setLoadingPlan(false);
      }
    }
    void loadPlan();
    return () => {
      ignore = true;
    };
  }, [itemId, onSessionExpired, planId, session.user.displayName, session.user.username, userId]);

  const premium = useMemo(() => {
    const source = item?.annual_premium_budget ?? item?.product.min_premium ?? 0;
    return toNumber(source, 0);
  }, [item]);

  const coverageOptions = useMemo(() => {
    if (!item) return [];
    const options = COVERAGE_OPTIONS[item.category] ?? [500000, 1000000];
    const merged = options.includes(coverageAmount) ? options : [...options, coverageAmount];
    return merged.sort((left, right) => left - right).map((value) => ({
      value,
      label: `${value.toLocaleString('zh-CN')} 元`,
    }));
  }, [coverageAmount, item]);

  const healthAllAnswered = HEALTH_QUESTIONS.every((question) => healthAnswers[question.key]);
  const hasAbnormalHealth = HEALTH_QUESTIONS.some((question) => healthAnswers[question.key] === 'yes');
  const beneficiary = beneficiaryType === '指定受益人' && beneficiaryName.trim()
    ? { type: '指定受益人', name: beneficiaryName.trim() }
    : { type: '法定受益人' };

  function canGoNext(): boolean {
    switch (currentStep) {
      case 0:
        return Boolean(item) && premium > 0;
      case 1:
        return agreed;
      case 2:
        return healthAllAnswered && !hasAbnormalHealth;
      case 3:
        return true;
      default:
        return false;
    }
  }

  function validateInsuredInfo(): string | null {
    if (!holderName.trim()) return '请填写投保人姓名';
    if (!insuredName.trim()) return '请填写被保人姓名';
    if (!/^\d{17}[\dXx]$/.test(insuredIdNo.trim())) return '请填写 18 位有效身份证号';
    if (!/^1\d{10}$/.test(insuredPhone.trim())) return '请填写 11 位手机号';
    if (beneficiaryType === '指定受益人' && !beneficiaryName.trim()) return '请填写指定受益人姓名';
    return null;
  }

  function goNext() {
    setError(null);
    if (currentStep === 3) {
      const validationError = validateInsuredInfo();
      if (validationError) {
        setError(validationError);
        return;
      }
    }
    if (!canGoNext()) return;
    setCurrentStep((step) => step + 1);
  }

  function goPrevious() {
    setError(null);
    setCurrentStep((step) => Math.max(0, step - 1));
  }

  async function handlePay() {
    if (!plan || !item || paying) return;
    setPaying(true);
    setError(null);
    try {
      let currentOrder = order;
      if (!currentOrder) {
        currentOrder = await createOrder(userId, {
          plan_id: plan.id,
          item_id: item.id,
          idempotency_key: idempotencyKeyRef.current,
          holder_name: holderName.trim(),
          insured_name: insuredName.trim(),
          insured_id_no: insuredIdNo.trim().toUpperCase(),
          insured_phone: insuredPhone.trim(),
          beneficiary,
          coverage_amount: coverageAmount,
          annual_premium: premium,
          payment_frequency: 'annual',
          health_disclosure: {
            answers: healthAnswers,
            abnormal: false,
            confirmed_at: new Date().toISOString(),
          },
        });
        setOrder(currentOrder);
      }
      const result = await payOrder(userId, currentOrder.id, paymentMethod);
      setPayResult(result);
      setOrder(result.order);
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 401) {
        onSessionExpired();
        return;
      }
      setError(reason instanceof Error ? reason.message : '支付失败，请稍后重试');
    } finally {
      setPaying(false);
    }
  }

  const isLastStep = currentStep === APPLICATION_STEPS.length - 1;

  function renderStepBody() {
    if (!item || !plan) return null;
    if (currentStep === 0) {
      return (
        <div className="apply-section">
          <Descriptions column={2} size="small" className="apply-descriptions">
            <Descriptions.Item label="投保产品">{item.product.name}</Descriptions.Item>
            <Descriptions.Item label="承保公司">{item.product.insurer || '—'}</Descriptions.Item>
            <Descriptions.Item label="险种">{formatCategoryLabel(item.category)}</Descriptions.Item>
            <Descriptions.Item label="适用人群">{item.product.target_group || '—'}</Descriptions.Item>
            {item.recommendation_reason ? (
              <Descriptions.Item label="推荐理由" span={2}>
                {item.recommendation_reason}
              </Descriptions.Item>
            ) : null}
          </Descriptions>
          <div className="apply-form-row">
            <label htmlFor="apply-coverage">保障额度</label>
            <Select
              id="apply-coverage"
              value={coverageAmount}
              options={coverageOptions}
              onChange={(value) => setCoverageAmount(value)}
              style={{ maxWidth: 320 }}
            />
          </div>
          <div className="apply-premium-card">
            <div>
              <span>参考年缴保费</span>
              <strong>¥{formatMoney(premium)}</strong>
            </div>
            <small>保费来自方案预算 / 产品最低保费参考，教学演示环境不构成真实报价。</small>
          </div>
        </div>
      );
    }

    if (currentStep === 1) {
      return (
        <div className="apply-section">
          <ul className="apply-notice-list">
            <li>本页面为教学演示投保流程，所有产品、保费与保单均为模拟数据，不构成真实保险承保。</li>
            <li>投保前请确认已阅读产品条款、投保须知与责任免除，具体保障责任以保险条款为准。</li>
            <li>投保人应如实填写被保人信息，证件号仅保存脱敏结果（保留前 4 位与后 4 位）。</li>
            <li>支付成功后系统将自动签发电子保单，并可在“我的保单”中查看。</li>
          </ul>
          <Checkbox checked={agreed} onChange={(event) => setAgreed(event.target.checked)}>
            我已阅读并同意《投保须知》《客户告知书》《保险条款》
          </Checkbox>
        </div>
      );
    }

    if (currentStep === 2) {
      return (
        <div className="apply-section">
          {HEALTH_QUESTIONS.map((question) => (
            <div className="apply-health-item" key={question.key}>
              <span>{question.label}</span>
              <Radio.Group
                value={healthAnswers[question.key]}
                onChange={(event) =>
                  setHealthAnswers((current) => ({
                    ...current,
                    [question.key]: event.target.value,
                  }))
                }
              >
                <Radio value="no">否</Radio>
                <Radio value="yes">是</Radio>
              </Radio.Group>
            </div>
          ))}
          {!healthAllAnswered ? (
            <Alert showIcon type="info" message="请完成全部健康告知问题后再进入下一步。" />
          ) : null}
          {hasAbnormalHealth ? (
            <Alert
              showIcon
              type="warning"
              message="存在健康告知异常"
              description="当前为标准体线上投保演示流程，健康告知存在“是”时暂不支持继续投保，请返回智能顾问咨询人工核保。"
            />
          ) : null}
        </div>
      );
    }

    if (currentStep === 3) {
      return (
        <div className="apply-section">
          <div className="apply-form-grid">
            <div className="apply-form-row">
              <label htmlFor="apply-holder">投保人姓名</label>
              <Input
                id="apply-holder"
                value={holderName}
                maxLength={20}
                placeholder="请输入投保人姓名"
                onChange={(event) => setHolderName(event.target.value)}
              />
            </div>
            <div className="apply-form-row">
              <label htmlFor="apply-insured">被保人姓名</label>
              <Input
                id="apply-insured"
                value={insuredName}
                maxLength={20}
                placeholder="请输入被保人姓名"
                onChange={(event) => setInsuredName(event.target.value)}
              />
            </div>
            <div className="apply-form-row">
              <label htmlFor="apply-idno">被保人证件号</label>
              <Input
                id="apply-idno"
                value={insuredIdNo}
                maxLength={18}
                placeholder="请输入 18 位身份证号"
                onChange={(event) => setInsuredIdNo(event.target.value)}
              />
            </div>
            <div className="apply-form-row">
              <label htmlFor="apply-phone">被保人手机号</label>
              <Input
                id="apply-phone"
                value={insuredPhone}
                maxLength={11}
                placeholder="请输入 11 位手机号"
                onChange={(event) => setInsuredPhone(event.target.value)}
              />
            </div>
            <div className="apply-form-row">
              <label>受益人</label>
              <Radio.Group
                value={beneficiaryType}
                onChange={(event) => setBeneficiaryType(event.target.value)}
              >
                <Radio value="法定受益人">法定受益人</Radio>
                <Radio value="指定受益人">指定受益人</Radio>
              </Radio.Group>
            </div>
            {beneficiaryType === '指定受益人' ? (
              <div className="apply-form-row">
                <label htmlFor="apply-beneficiary">指定受益人姓名</label>
                <Input
                  id="apply-beneficiary"
                  value={beneficiaryName}
                  maxLength={20}
                  placeholder="请输入受益人姓名"
                  onChange={(event) => setBeneficiaryName(event.target.value)}
                />
              </div>
            ) : null}
          </div>
          <Alert
            showIcon
            type="info"
            message={`保障额度 ¥${formatMoney(coverageAmount)}，年缴保费 ¥${formatMoney(premium)}，保障期间 1 年。`}
          />
        </div>
      );
    }

    return (
      <div className="apply-section">
        <Descriptions column={2} size="small" bordered className="apply-descriptions">
          <Descriptions.Item label="投保产品" span={2}>{item.product.name}</Descriptions.Item>
          <Descriptions.Item label="方案名称">{plan.plan_name}</Descriptions.Item>
          <Descriptions.Item label="保险期间">1 年（自支付成功起生效）</Descriptions.Item>
          <Descriptions.Item label="投保人">{holderName}</Descriptions.Item>
          <Descriptions.Item label="被保人">{insuredName}</Descriptions.Item>
          <Descriptions.Item label="保障额度">¥{formatMoney(coverageAmount)}</Descriptions.Item>
          <Descriptions.Item label="受益人">
            {beneficiaryType === '指定受益人' ? `指定受益人：${beneficiaryName}` : '法定受益人'}
          </Descriptions.Item>
          <Descriptions.Item label="健康告知">全部为“否”，标准体承保</Descriptions.Item>
          <Descriptions.Item label="年缴保费">
            <strong>¥{formatMoney(premium)}</strong>
          </Descriptions.Item>
        </Descriptions>
        <div className="apply-form-row">
          <label>支付方式</label>
          <Radio.Group
            value={paymentMethod}
            onChange={(event) => setPaymentMethod(event.target.value)}
            options={PAYMENT_METHODS}
          />
        </div>
        <Alert
          showIcon
          type="info"
          message="教学演示环境为模拟支付，不会产生真实扣款。支付成功后自动签发电子保单并更新方案投保状态。"
        />
      </div>
    );
  }

  return (
    <div className="application-page">
      <header className="advisor-header">
        <div className="brand">
          <span className="brand__mark"><SafetyCertificateOutlined /></span>
          <span><strong>乐享保</strong><small>投保流程</small></span>
        </div>
        <div>
          <span className="user-chip">
            <span className="user-avatar" aria-hidden="true">
              {(session.user.displayName || session.user.username).slice(0, 1)}
            </span>
            <span className="user-name">{session.user.displayName || session.user.username}</span>
          </span>
          <Button icon={<ArrowLeftOutlined />} onClick={onBack}>返回顾问</Button>
        </div>
      </header>

      <main className="application-shell">
        <section className="application-header">
          <div>
            <span>投保申请</span>
            <h1>{item ? item.product.name : '正在加载投保方案…'}</h1>
            <p>完成保费试算、客户告知、健康告知、保单信息确认与支付后，系统将自动签发电子保单。</p>
          </div>
        </section>

        {loadingPlan ? (
          <div className="application-flow apply-loading"><Spin /></div>
        ) : loadError ? (
          <div className="application-flow">
            <Alert
              showIcon
              type="warning"
              message="无法进入投保流程"
              description={loadError}
              action={<Button onClick={onBack}>返回顾问</Button>}
            />
          </div>
        ) : item && item.status === 'insured' && !payResult ? (
          <div className="application-flow">
            <Alert
              showIcon
              type="success"
              message="该方案项已完成投保"
              description="无需重复投保，可在“我的保单”中查看保单详情。"
              action={<Button type="primary" onClick={onViewPolicies}>查看我的保单</Button>}
            />
          </div>
        ) : payResult ? (
          <div className="application-flow">
            <Result
              status="success"
              title="投保成功，保单已生效"
              subTitle={`订单号 ${payResult.order.order_number}，共签发 ${payResult.policies.length} 张电子保单。`}
              extra={[
                <Button type="primary" key="policies" onClick={onViewPolicies}>
                  查看我的保单
                </Button>,
                <Button key="back" onClick={onBack}>返回顾问</Button>,
              ]}
            />
            <Descriptions column={2} size="small" bordered className="apply-descriptions">
              <Descriptions.Item label="订单号">{payResult.order.order_number}</Descriptions.Item>
              <Descriptions.Item label="支付流水号">{payResult.order.payment_txn_no || '—'}</Descriptions.Item>
              <Descriptions.Item label="支付时间">{formatDate(payResult.order.paid_at)}</Descriptions.Item>
              <Descriptions.Item label="支付金额">¥{formatMoney(payResult.order.total_premium)}</Descriptions.Item>
            </Descriptions>
            <div className="apply-policy-list">
              {payResult.policies.map((policy) => (
                <div className="apply-policy-card" key={policy.id}>
                  <div>
                    <strong>{policy.product?.name || item?.product.name || '电子保单'}</strong>
                    <span>保单号：{policy.policy_number}</span>
                  </div>
                  <div>
                    <span>投保单号：{policy.application_no || '—'}</span>
                    <span>
                      保障期间：{formatDate(policy.effective_at)} 至 {formatDate(policy.expires_at)}
                    </span>
                  </div>
                  <div>
                    <span>被保人：{policy.insured_name || '—'}</span>
                    <span>年缴保费：¥{formatMoney(policy.premium_amount)}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <section className="application-flow">
            <Steps current={currentStep} items={APPLICATION_STEPS} />
            {error ? <Alert showIcon type="error" message={error} /> : null}
            <div className="application-step-body">
              <h2>{APPLICATION_STEPS[currentStep].title}</h2>
              {renderStepBody()}
              <div className="application-actions">
                {currentStep > 0 ? (
                  <Button onClick={goPrevious} disabled={paying}>上一步</Button>
                ) : null}
                {isLastStep ? (
                  <Button
                    type="primary"
                    icon={<PayCircleOutlined />}
                    loading={paying}
                    onClick={() => void handlePay()}
                  >
                    确认支付 ¥{formatMoney(premium)}
                  </Button>
                ) : (
                  <Button type="primary" disabled={!canGoNext()} onClick={goNext}>
                    下一步
                  </Button>
                )}
              </div>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
