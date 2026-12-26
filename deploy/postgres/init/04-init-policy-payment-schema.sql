-- 投保、保单、支付闭环所需的增量字段。
-- 说明：在原有业务基线表（01-init-biz-schema.sql）上做幂等增量修改，
-- 不新建表，复用 insurance_plans / insurance_plan_items / orders / policies。

-- 1. 保险方案：补充方案说明字段与版本号（接口文档中的 budget_note / version）
ALTER TABLE insurance_plans
    ADD COLUMN IF NOT EXISTS budget_note TEXT,
    ADD COLUMN IF NOT EXISTS version INT NOT NULL DEFAULT 1;

COMMENT ON COLUMN insurance_plans.budget_note IS '预算说明';
COMMENT ON COLUMN insurance_plans.version IS '方案版本号，每次保存自增';

-- 2. 投保订单：记录投保信息、支付结果与出单关联
ALTER TABLE orders
    ADD COLUMN IF NOT EXISTS plan_id UUID REFERENCES insurance_plans(id),
    ADD COLUMN IF NOT EXISTS item_id UUID REFERENCES insurance_plan_items(id),
    ADD COLUMN IF NOT EXISTS applicant JSONB,
    ADD COLUMN IF NOT EXISTS payment_method VARCHAR(30),
    ADD COLUMN IF NOT EXISTS payment_txn_no VARCHAR(80),
    ADD COLUMN IF NOT EXISTS paid_at TIMESTAMP WITH TIME ZONE,
    ADD COLUMN IF NOT EXISTS policy_ids UUID[] NOT NULL DEFAULT '{}';

CREATE UNIQUE INDEX IF NOT EXISTS uk_orders_payment_txn_no
    ON orders(payment_txn_no)
    WHERE payment_txn_no IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_orders_user_created
    ON orders(user_id, created_at DESC);

COMMENT ON COLUMN orders.plan_id IS '来源保险方案，可为空';
COMMENT ON COLUMN orders.item_id IS '来源方案项，可为空';
COMMENT ON COLUMN orders.applicant IS '投保人/被保人/受益人/健康告知快照（证件号仅存脱敏值）';
COMMENT ON COLUMN orders.payment_method IS '模拟支付方式：mock_wechat / mock_alipay / mock_balance';
COMMENT ON COLUMN orders.payment_txn_no IS '模拟支付流水号';
COMMENT ON COLUMN orders.paid_at IS '支付完成时间';
COMMENT ON COLUMN orders.policy_ids IS '支付成功后生成的保单主键列表';

-- 3. 保单：补充来源订单/方案关联，便于从保单回溯投保单
ALTER TABLE policies
    ADD COLUMN IF NOT EXISTS order_id UUID REFERENCES orders(id),
    ADD COLUMN IF NOT EXISTS plan_id UUID REFERENCES insurance_plans(id),
    ADD COLUMN IF NOT EXISTS plan_item_id UUID REFERENCES insurance_plan_items(id);

CREATE INDEX IF NOT EXISTS idx_policies_order
    ON policies(order_id);

COMMENT ON COLUMN policies.order_id IS '来源投保订单';
COMMENT ON COLUMN policies.plan_id IS '来源保险方案';
COMMENT ON COLUMN policies.plan_item_id IS '来源方案项';

-- 4. 订单状态与保单状态约束已存在，补充一条状态说明
COMMENT ON COLUMN orders.status IS '订单状态：pending_payment 待支付 / pending_policy 出单中 / paid 已支付 / completed 已出单 / cancelled 已取消';
