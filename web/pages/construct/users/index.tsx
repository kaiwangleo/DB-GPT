import { inviteUser, listUsers, resetUserPassword, unwrapAuthResponse } from '@/client/api/auth';
import { AuthTemporaryPasswordResponse, AuthUser } from '@/types/userinfo';
import { CopyOutlined, EyeInvisibleOutlined, EyeOutlined } from '@ant-design/icons';
import { Button, Card, Form, Input, Modal, Space, Table, Tag, message } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import copy from 'copy-to-clipboard';
import { useEffect, useState } from 'react';

export default function UsersPage() {
  const [users, setUsers] = useState<AuthUser[]>([]);
  const [loading, setLoading] = useState(false);
  const [inviteLoading, setInviteLoading] = useState(false);
  const [temporaryPassword, setTemporaryPassword] = useState<AuthTemporaryPasswordResponse | null>(null);
  const [temporaryPasswordVisible, setTemporaryPasswordVisible] = useState(true);

  const openTemporaryPassword = (result: AuthTemporaryPasswordResponse) => {
    setTemporaryPassword(result);
    setTemporaryPasswordVisible(true);
  };

  const closeTemporaryPassword = () => {
    setTemporaryPassword(null);
    setTemporaryPasswordVisible(true);
  };

  const handleCopyTemporaryPassword = () => {
    const value = temporaryPassword?.temporary_password;
    if (!value) return;
    if (copy(value)) {
      message.success('临时密码已复制');
    } else {
      message.error('复制失败，请手动复制');
    }
  };

  const refresh = async () => {
    setLoading(true);
    try {
      const response = await listUsers();
      setUsers(unwrapAuthResponse<AuthUser[]>(response));
    } catch {
      // The shared interceptor handles authorization failures.
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void refresh();
  }, []);

  const action = async (fn: () => Promise<any>, success: string) => {
    try {
      const response = await fn();
      message.success(success);
      const result = response ? unwrapAuthResponse<any>(response) : null;
      if (result?.temporary_password) openTemporaryPassword(result as AuthTemporaryPasswordResponse);
      await refresh();
    } catch (err: any) {
      message.error(err?.response?.data?.detail?.message || '操作失败');
    }
  };

  const columns: ColumnsType<AuthUser> = [
    { title: '邮箱', dataIndex: 'email', key: 'email' },
    { title: '显示名称', dataIndex: 'display_name', key: 'display_name' },
    {
      title: '角色',
      dataIndex: 'role',
      key: 'role',
      render: role => <Tag color={role === 'admin' ? 'blue' : 'default'}>{role}</Tag>,
    },
    { title: '状态', dataIndex: 'status', key: 'status' },
    {
      title: '首次改密',
      dataIndex: 'password_change_required',
      key: 'password_change_required',
      render: value => (value ? '是' : '否'),
    },
    {
      title: '操作',
      key: 'actions',
      render: (_, user) => (
        <Space wrap>
          <Button size='small' onClick={() => action(() => resetUserPassword(user.id), '密码已重置')}>
            重置密码
          </Button>
        </Space>
      ),
    },
  ];

  const submitInvite = async (values: { email: string; display_name: string }) => {
    setInviteLoading(true);
    try {
      const response = await inviteUser({ ...values, role: 'user' });
      openTemporaryPassword(unwrapAuthResponse<AuthTemporaryPasswordResponse>(response));
      message.success('邀请创建成功');
      await refresh();
    } catch (err: any) {
      message.error(err?.response?.data?.detail?.message || '创建邀请失败');
    } finally {
      setInviteLoading(false);
    }
  };

  return (
    <div className='h-full overflow-auto p-6'>
      <Card title='用户管理' className='mb-6'>
        <Form layout='inline' onFinish={submitInvite}>
          <Form.Item name='email' rules={[{ required: true, type: 'email', message: '请输入有效邮箱' }]}>
            <Input placeholder='企业邮箱' />
          </Form.Item>
          <Form.Item name='display_name' rules={[{ required: true, message: '请输入显示名称' }]}>
            <Input placeholder='显示名称' />
          </Form.Item>
          <Button type='primary' htmlType='submit' loading={inviteLoading}>
            创建邀请
          </Button>
        </Form>
      </Card>
      <Card title='账号列表'>
        <Table rowKey='id' loading={loading} columns={columns} dataSource={users} scroll={{ x: 900 }} />
      </Card>
      <Modal
        open={!!temporaryPassword}
        title='临时密码（仅显示一次）'
        footer={
          <Button type='primary' onClick={closeTemporaryPassword}>
            我已安全保存
          </Button>
        }
        onCancel={closeTemporaryPassword}
        maskClosable={false}
      >
        <p>请通过安全渠道将以下临时密码交给用户，关闭后将无法再次查看：</p>
        <div className='flex items-center gap-2'>
          <Input
            readOnly
            type={temporaryPasswordVisible ? 'text' : 'password'}
            value={temporaryPassword?.temporary_password || ''}
            aria-label='临时密码'
            className='flex-1 font-mono tracking-wide'
          />
          <Button
            type='text'
            aria-label={temporaryPasswordVisible ? '隐藏临时密码' : '显示临时密码'}
            icon={temporaryPasswordVisible ? <EyeInvisibleOutlined /> : <EyeOutlined />}
            onClick={() => setTemporaryPasswordVisible(value => !value)}
          />
          <Button icon={<CopyOutlined />} onClick={handleCopyTemporaryPassword}>
            复制
          </Button>
        </div>
      </Modal>
    </div>
  );
}
