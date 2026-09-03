import { useAuth } from '@/app/auth-context';
import { login, unwrapAuthResponse } from '@/client/api/auth';
import AuthShell from '@/new-components/auth/AuthShell';
import { AuthLoginResponse } from '@/types/userinfo';
import { LockOutlined, MailOutlined } from '@ant-design/icons';
import { Alert, Button, Form, Input } from 'antd';
import { useRouter } from 'next/router';
import { useEffect, useRef, useState } from 'react';

type LoginFormValues = {
  email: string;
  password: string;
};

export default function LoginPage() {
  const router = useRouter();
  const { establishSession, refreshUser } = useAuth();
  const [form] = Form.useForm<LoginFormValues>();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [hydrated, setHydrated] = useState(false);
  const submittingRef = useRef(false);

  useEffect(() => {
    // The server-rendered page is hidden until Next has attached React event
    // handlers. Keep the controls disabled for the tiny gap between the first
    // paint and hydration so a click cannot be swallowed by an inert button or
    // cause a native fallback submit.
    setHydrated(true);
  }, []);

  const submit = async (values: LoginFormValues) => {
    // Ignore duplicate clicks/Enter events before React has had a chance to
    // re-render the loading state. Two concurrent login requests can rotate the
    // session cookie twice and make the first navigation look unsuccessful.
    if (submittingRef.current) return;
    submittingRef.current = true;
    setLoading(true);
    setError('');
    let navigationStarted = false;
    try {
      const loginResponse = await login(values.email.trim(), values.password);
      const loginPayload = unwrapAuthResponse<AuthLoginResponse>(loginResponse);
      if (loginPayload?.user) {
        establishSession(loginPayload.user);
      } else {
        // Older deployments may return only a status envelope. In that case
        // fall back to the session probe; current auth responses always include
        // the authenticated user and do not need a second request here.
        const authenticatedUser = await refreshUser();
        if (!authenticatedUser) {
          throw new Error('Unable to establish authenticated session');
        }
      }
      const requestedNext = typeof router.query.next === 'string' ? router.query.next : '';
      const next =
        requestedNext.startsWith('/') && !requestedNext.startsWith('//') && !requestedNext.startsWith('/login')
          ? requestedNext
          : '/';
      // Do not await a client-side route transition here. The home page is a
      // very large on-demand bundle in development and can take a long time to
      // compile (or fail with an out-of-memory error). Awaiting router.replace
      // makes that unrelated page-load problem enter this catch block and show
      // a misleading "email or password" error. A hard replace starts the
      // protected page with the freshly set session cookie and keeps login
      // success independent from Next's route-loader promise.
      if (typeof window !== 'undefined') {
        navigationStarted = true;
        window.location.replace(next);
      } else {
        await router.replace(next);
      }
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setError(detail?.message || '邮箱或密码错误，请重试。');
    } finally {
      // A hard navigation is already in progress. Resetting the state in the
      // same task would briefly paint the login form again before the browser
      // leaves the page, which is the flash users reported.
      if (!navigationStarted) {
        submittingRef.current = false;
        setLoading(false);
      }
    }
  };

  return (
    <AuthShell
      title='企业邮箱登录'
      description='请使用管理员邀请的企业邮箱和密码登录。'
      supportHint='如需重置密码，请联系管理员。'
    >
      {error && <Alert className='mb-4' type='error' showIcon message={error} />}
      {/*
       * Do not render a native HTML form here. The page is server-rendered and
       * the login bundle is relatively large; before hydration a native submit
       * would navigate back to /login and look like the first click was ignored.
       * Render a non-form DOM element so Ant Design can apply its vertical
       * layout context without enabling native browser submission. The
       * button/Enter handlers below explicitly invoke the controlled form
       * instance.
       */}
      <Form<LoginFormValues>
        form={form}
        component='div'
        layout='vertical'
        className='ant-form-vertical'
        onFinish={submit}
        autoComplete='on'
      >
          <Form.Item label='企业邮箱' name='email' rules={[{ required: true, type: 'email', message: '请输入有效邮箱' }]}>
            <Input
              disabled={!hydrated || loading}
              prefix={<MailOutlined className='text-slate-400' />}
              autoComplete='username'
              onPressEnter={() => {
                if (hydrated && !loading) form.submit();
              }}
              placeholder='请输入企业邮箱'
            />
          </Form.Item>
          <Form.Item label='密码' name='password' rules={[{ required: true, message: '请输入密码' }]}>
            <Input.Password
              disabled={!hydrated || loading}
              prefix={<LockOutlined className='text-slate-400' />}
              autoComplete='current-password'
              onPressEnter={() => {
                if (hydrated && !loading) form.submit();
              }}
              placeholder='请输入密码'
            />
          </Form.Item>
          <Button
            type='primary'
            htmlType='button'
            onClick={() => {
              if (hydrated && !loading) form.submit();
            }}
            disabled={!hydrated}
            loading={loading}
            block
            className='h-11 rounded-lg text-sm font-medium'
          >
            {!hydrated ? '准备中...' : loading ? '登录中...' : '登录'}
          </Button>
      </Form>
    </AuthShell>
  );
}
