import { changePassword, getCurrentUser, initialPasswordChange, unwrapAuthResponse } from '@/client/api/auth';
import AuthShell from '@/new-components/auth/AuthShell';
import { KeyOutlined, LockOutlined } from '@ant-design/icons';
import { Alert, Button, Form, Input } from 'antd';
import { useRouter } from 'next/router';
import { useEffect, useState } from 'react';

export default function ChangePasswordPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [email, setEmail] = useState('');
  const [mustChangePassword, setMustChangePassword] = useState(true);

  useEffect(() => {
    void getCurrentUser()
      .then(response => {
        const user = unwrapAuthResponse<any>(response);
        setEmail(user.email);
        setMustChangePassword(Boolean(user.password_change_required));
      })
      .catch(() => router.replace('/login'));
  }, [router]);

  const submit = async (values: { current_password?: string; new_password: string; confirm: string }) => {
    setError('');
    setLoading(true);
    try {
      if (mustChangePassword) {
        await initialPasswordChange(values.new_password);
      } else {
        await changePassword(values.current_password || '', values.new_password);
      }
      await router.replace('/');
    } catch (err: any) {
      setError(err?.response?.data?.detail?.message || '密码修改失败，请检查密码长度后重试。');
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthShell
      title={mustChangePassword ? '首次设置密码' : '修改密码'}
      description={
        mustChangePassword ? '为了保护账号安全，请先修改管理员提供的临时密码。' : `账号：${email || '当前登录用户'}`
      }
      supportHint='密码至少 12 个字符，请妥善保管。'
    >
      {error && <Alert className='mb-4' type='error' showIcon message={error} />}
      <Form layout='vertical' onFinish={submit}>
        {!mustChangePassword && (
          <Form.Item label='当前密码' name='current_password' rules={[{ required: true, message: '请输入当前密码' }]}>
            <Input.Password
              prefix={<LockOutlined className='text-slate-400' />}
              autoComplete='current-password'
              placeholder='请输入当前密码'
            />
          </Form.Item>
        )}
        <Form.Item
          label='新密码'
          name='new_password'
          rules={[{ required: true, min: 12, message: '密码至少 12 个字符' }]}
        >
          <Input.Password
            prefix={<KeyOutlined className='text-slate-400' />}
            autoComplete='new-password'
            placeholder='请输入新密码'
          />
        </Form.Item>
        <Form.Item
          label='确认新密码'
          name='confirm'
          dependencies={['new_password']}
          rules={[
            { required: true, message: '请再次输入密码' },
            ({ getFieldValue }) => ({
              validator(_, value) {
                return !value || getFieldValue('new_password') === value
                  ? Promise.resolve()
                  : Promise.reject(new Error('两次密码不一致'));
              },
            }),
          ]}
        >
          <Input.Password
            prefix={<KeyOutlined className='text-slate-400' />}
            autoComplete='new-password'
            placeholder='请再次输入新密码'
          />
        </Form.Item>
        <Button type='primary' htmlType='submit' loading={loading} block className='h-11 rounded-lg'>
          {loading ? '保存中...' : '保存并继续'}
        </Button>
      </Form>
    </AuthShell>
  );
}
