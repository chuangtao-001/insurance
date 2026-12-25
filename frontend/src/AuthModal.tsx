import { LockOutlined, SafetyCertificateOutlined, UserOutlined } from '@ant-design/icons';
import { Alert, Form, Input, Modal } from 'antd';
import { useState } from 'react';

import { login, register } from './api';
import type { AuthSession } from './types';

interface AuthModalProps {
  open: boolean;
  onCancel: () => void;
  onSuccess: (session: AuthSession) => void;
}

interface AuthFormValues {
  username: string;
  password: string;
}

interface RegisterFormValues {
  username: string;
  email: string;
  password: string;
}

type Mode = 'login' | 'register';

export function AuthModal({
  open,
  onCancel,
  onSuccess,
}: AuthModalProps) {
  const [mode, setMode] = useState<Mode>('login');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submitLogin(values: AuthFormValues) {
    setSubmitting(true);
    setError(null);
    try {
      const session = await login(values.username, values.password);
      onSuccess(session);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : '登录失败');
    } finally {
      setSubmitting(false);
    }
  }

  async function submitRegister(values: RegisterFormValues) {
    setSubmitting(true);
    setError(null);
    try {
      const session = await register(values.username, values.email, values.password);
      onSuccess(session);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : '注册失败');
    } finally {
      setSubmitting(false);
    }
  }

  function switchMode(next: Mode) {
    setMode(next);
    setError(null);
  }

  return (
    <Modal
      open={open}
      title={null}
      footer={null}
      width={430}
      className="auth-dialog"
      onCancel={onCancel}
      destroyOnHidden
      centered
    >
      <div className="auth-modal">
        <div className="auth-modal__hero">
          <span className="auth-modal__mark"><SafetyCertificateOutlined /></span>
          <h2>欢迎来到安心保</h2>
          <p>登录后可使用智能顾问服务，获取专属保障方案</p>
        </div>
        <div className="auth-modal__form">
          {error ? (
            <Alert
              className="auth-modal__error"
              type="error"
              showIcon
              message={error}
              style={{ marginBottom: 16 }}
            />
          ) : null}

          {mode === 'login' ? (
            <Form<AuthFormValues>
              layout="vertical"
              onFinish={submitLogin}
              requiredMark={false}
            >
              <Form.Item
                label="用户名 / 邮箱"
                name="username"
                rules={[{ required: true, message: '请输入用户名或邮箱' }]}
              >
                <Input prefix={<UserOutlined />} size="large" placeholder="demo" />
              </Form.Item>
              <Form.Item
                label="密码"
                name="password"
                rules={[{ required: true, min: 6, message: '密码至少需要 6 位' }]}
              >
                <Input.Password prefix={<LockOutlined />} size="large" placeholder="demo123" />
              </Form.Item>
              <button className="auth-submit" type="submit" disabled={submitting}>
                {submitting ? '登录中…' : '登录'}
              </button>
            </Form>
          ) : (
            <Form<RegisterFormValues>
              layout="vertical"
              onFinish={submitRegister}
              requiredMark={false}
            >
              <Form.Item
                label="用户名"
                name="username"
                rules={[{ required: true, message: '请输入用户名' }]}
              >
                <Input prefix={<UserOutlined />} size="large" />
              </Form.Item>
              <Form.Item
                label="邮箱"
                name="email"
                rules={[
                  { required: true, message: '请输入邮箱' },
                  { type: 'email', message: '邮箱格式错误' },
                ]}
              >
                <Input size="large" />
              </Form.Item>
              <Form.Item
                label="密码"
                name="password"
                rules={[{ required: true, min: 6, message: '密码至少需要 6 位' }]}
              >
                <Input.Password prefix={<LockOutlined />} size="large" />
              </Form.Item>
              <button className="auth-submit" type="submit" disabled={submitting}>
                {submitting ? '注册中…' : '注册'}
              </button>
            </Form>
          )}

          <p className="auth-modal__hint">
            {mode === 'login' ? (
              <>
                还没有账号？{' '}
                <a onClick={() => switchMode('register')}>立即注册</a>
              </>
            ) : (
              <>
                已有账号？{' '}
                <a onClick={() => switchMode('login')}>返回登录</a>
              </>
            )}
          </p>
        </div>
      </div>
    </Modal>
  );
}
