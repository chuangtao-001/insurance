import {
  ArrowRightOutlined,
  CustomerServiceOutlined,
  FileSearchOutlined,
  LoginOutlined,
  SafetyCertificateOutlined,
  TeamOutlined,
} from '@ant-design/icons';
import { Alert, Button, Empty, Modal, Segmented, Skeleton } from 'antd';
import { useEffect, useState } from 'react';

import { listProducts } from './api';
import { AuthModal } from './AuthModal';
import { CATEGORY_LABELS } from './categoryLabels';
import { ProductCard } from './ProductCard';
import type { AuthSession, InsuranceCategory, Product } from './types';

type CategoryFilter = InsuranceCategory | 'all';

const CATEGORY_OPTIONS: Array<{ label: string; value: CategoryFilter }> = [
  { label: '全部', value: 'all' },
  { label: '医疗险', value: 'medical' },
  { label: '重疾险', value: 'critical_illness' },
  { label: '寿险', value: 'life' },
  { label: '意外险', value: 'accident' },
];

interface HomePageProps {
  session: AuthSession | null;
  initialAuthOpen?: boolean;
  onAuthenticated: (session: AuthSession) => void;
  onLogout: () => void;
  onConsult: () => void;
  onPolicies?: () => void;
}

export function HomePage({
  session,
  initialAuthOpen = false,
  onAuthenticated,
  onLogout,
  onConsult,
  onPolicies,
}: HomePageProps) {
  const [category, setCategory] = useState<CategoryFilter>('all');
  const [products, setProducts] = useState<Product[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [authOpen, setAuthOpen] = useState(initialAuthOpen);
  const [consultAfterLogin, setConsultAfterLogin] = useState(initialAuthOpen);
  const [selectedProduct, setSelectedProduct] = useState<Product | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    listProducts(category, controller.signal)
      .then(setProducts)
      .catch((reason) => {
        if (reason instanceof DOMException && reason.name === 'AbortError') return;
        setError(reason instanceof Error ? reason.message : '产品加载失败');
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [category, reloadKey]);

  function openAuth(continueToAdvisor = false) {
    setConsultAfterLogin(continueToAdvisor);
    setAuthOpen(true);
  }

  function consult() {
    if (session) {
      onConsult();
      return;
    }
    openAuth(true);
  }

  function authenticated(nextSession: AuthSession) {
    onAuthenticated(nextSession);
    setAuthOpen(false);
    if (consultAfterLogin) onConsult();
    setConsultAfterLogin(false);
  }

  const displayName = session ? session.user.displayName || session.user.username : '';

  return (
    <div className="page-shell">
      <header className="site-header">
        <div className="site-header__inner">
          <a className="brand" href="/" aria-label="乐享保首页">
            <span className="brand__mark"><SafetyCertificateOutlined /></span>
            <span><strong>乐享保</strong><small>保险优选平台</small></span>
          </a>
          <nav className="site-nav" aria-label="主导航">
            <a className="is-active" href="#products">保险产品</a>
            <a href="#service">服务保障</a>
          </nav>
          <div className="site-actions">
            {session ? (
              <>
                <Button type="text" onClick={() => onPolicies?.()}>我的保单</Button>
                <span className="user-chip">
                  <span className="user-avatar" aria-hidden="true">{displayName.slice(0, 1)}</span>
                  <span className="user-name">{displayName}</span>
                </span>
                <Button type="text" onClick={onLogout}>退出</Button>
              </>
            ) : (
              <Button type="primary" icon={<LoginOutlined />} onClick={() => openAuth()}>
                登录
              </Button>
            )}
          </div>
        </div>
      </header>

      <main>
        <section className="hero">
          <div className="hero__glow hero__glow--one" aria-hidden="true" />
          <div className="hero__glow hero__glow--two" aria-hidden="true" />
          <div className="hero__grid" aria-hidden="true" />
          <div className="hero__inner">
            <div className="hero__content">
              <span className="hero__eyebrow">
                <SafetyCertificateOutlined />
                乐享保 · 保险优选平台
              </span>
              <h1>选对保障，<em>更从容</em>地面对生活</h1>
              <p>汇集多家保险公司产品，按需求清晰比较，保费以实际试算结果为准。</p>
              <div className="hero__actions">
                <Button type="primary" size="large" icon={<CustomerServiceOutlined />} onClick={consult}>
                  让顾问帮我选
                </Button>
                <a className="hero__link" href="#products">
                  浏览全部产品 <ArrowRightOutlined />
                </a>
              </div>
            </div>
            <div className="hero__trust" aria-label="服务优势">
              <div className="hero__trust-item">
                <strong>多家保司</strong>
                <span>优质产品汇集</span>
              </div>
              <div className="hero__trust-item">
                <strong>条款可查</strong>
                <span>重点清晰透明</span>
              </div>
              <div className="hero__trust-item">
                <strong>1 对 1 顾问</strong>
                <span>按需组合方案</span>
              </div>
            </div>
          </div>
        </section>

        <section className="products-section" id="products">
          <div className="products-heading">
            <div>
              <span className="section-eyebrow">保险产品</span>
              <h2>找到适合你的保障</h2>
              <p>根据保障需求选择合适的产品类型</p>
            </div>
            <span className="products-count">{loading ? '正在加载' : `共 ${products.length} 款产品`}</span>
          </div>
          <div className="category-filter" aria-label="按保险类型筛选">
            <Segmented<CategoryFilter>
              value={category}
              options={CATEGORY_OPTIONS}
              onChange={setCategory}
            />
          </div>

          {error ? (
            <Alert
              className="products-alert"
              type="error"
              showIcon
              message="产品加载失败"
              description={error}
              action={<Button onClick={() => setReloadKey((value) => value + 1)}>重新加载</Button>}
            />
          ) : null}

          {loading ? (
            <div className="product-grid" aria-label="产品加载中">
              {Array.from({ length: 6 }, (_, index) => (
                <div className="product-skeleton" key={index}><Skeleton active /></div>
              ))}
            </div>
          ) : products.length ? (
            <div className="product-grid">
              {products.map((product) => (
                <ProductCard key={product.id} product={product} onView={setSelectedProduct} />
              ))}
            </div>
          ) : (
            <Empty description="该类型暂时没有可展示的产品" />
          )}
        </section>

        <section className="service-strip" id="service">
          <div>
            <span className="service-icon"><SafetyCertificateOutlined /></span>
            <strong>多家产品</strong>
            <span>覆盖常见保障需求</span>
          </div>
          <div>
            <span className="service-icon"><FileSearchOutlined /></span>
            <strong>信息清晰</strong>
            <span>条款重点集中展示</span>
          </div>
          <div>
            <span className="service-icon"><TeamOutlined /></span>
            <strong>顾问协助</strong>
            <span>按预算和需求组合建议</span>
          </div>
        </section>
      </main>

      <footer className="site-footer">保险产品信息仅供参考，具体保障责任以保险合同和实际投保页面为准。</footer>

      <AuthModal
        open={authOpen}
        onCancel={() => {
          setAuthOpen(false);
          setConsultAfterLogin(false);
        }}
        onSuccess={authenticated}
      />

      <Modal
        open={selectedProduct !== null}
        title={null}
        footer={[
          <Button key="close" onClick={() => setSelectedProduct(null)}>关闭</Button>,
          <Button key="consult" type="primary" onClick={consult}>咨询顾问</Button>,
        ]}
        onCancel={() => setSelectedProduct(null)}
        width={640}
        className="product-detail-dialog"
      >
        {selectedProduct ? (
          <div className="product-detail">
            <span className="section-eyebrow">{CATEGORY_LABELS[selectedProduct.category]}</span>
            <h2>{selectedProduct.name}</h2>
            <p>{selectedProduct.description}</p>
            <dl>
              <div><dt>承保公司</dt><dd>{selectedProduct.insurer}</dd></div>
              <div><dt>保险类型</dt><dd>{CATEGORY_LABELS[selectedProduct.category]}</dd></div>
              <div><dt>适合人群</dt><dd>{selectedProduct.target_group}</dd></div>
              <div><dt>保费参考</dt><dd>¥{selectedProduct.min_premium.toLocaleString('zh-CN')} 起/年</dd></div>
            </dl>
            <h4>产品亮点</h4>
            <ul>{selectedProduct.highlights.map((item) => <li key={item}>{item}</li>)}</ul>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}
