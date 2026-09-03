import { useAuth } from '@/app/auth-context';
import { AuthUser } from '@/types/userinfo';
import { KeyOutlined, LogoutOutlined, SettingOutlined, TeamOutlined, UserOutlined } from '@ant-design/icons';
import { Avatar, Descriptions, Divider, Dropdown, MenuProps, Modal } from 'antd';
import cls from 'classnames';
import { useRouter } from 'next/router';
import { useMemo, useState } from 'react';

type UserMenuProps = {
  variant?: 'header' | 'sidebar' | 'avatar';
};

function roleLabel(user?: AuthUser | null) {
  return user?.role === 'admin' ? '管理员' : '普通用户';
}

function displayName(user?: AuthUser | null) {
  return user?.display_name || user?.nick_name || user?.email || '用户';
}

function initials(user?: AuthUser | null) {
  const name = displayName(user).trim();
  return name.slice(0, 1).toUpperCase();
}

export default function UserMenu({ variant = 'header' }: UserMenuProps) {
  const { user, signOut } = useAuth();
  const router = useRouter();
  const [profileOpen, setProfileOpen] = useState(false);

  const items = useMemo<MenuProps['items']>(() => {
    const accountItems: NonNullable<MenuProps['items']> = [
      { key: 'profile', icon: <UserOutlined />, label: '个人信息' },
      { key: 'change-password', icon: <KeyOutlined />, label: '修改密码' },
    ];
    if (user?.role === 'admin') {
      accountItems.push({ key: 'users', icon: <TeamOutlined />, label: '用户管理' });
    }
    accountItems.push(
      { type: 'divider' },
      { key: 'logout', icon: <LogoutOutlined />, danger: true, label: '退出登录' },
    );
    return accountItems;
  }, [user?.role]);

  const handleMenuClick: MenuProps['onClick'] = async ({ key }) => {
    if (key === 'profile') {
      setProfileOpen(true);
    } else if (key === 'change-password') {
      await router.push('/change-password');
    } else if (key === 'users' && user?.role === 'admin') {
      await router.push('/construct/users');
    } else if (key === 'logout') {
      await signOut();
      await router.replace('/login');
    }
  };

  const compact = variant === 'avatar';
  const sidebar = variant === 'sidebar';

  return (
    <>
      <Dropdown
        trigger={['click']}
        placement={sidebar ? 'topLeft' : 'bottomRight'}
        menu={{ items, onClick: handleMenuClick }}
        dropdownRender={menu => (
          <div className='min-w-[260px] overflow-hidden rounded-xl border border-gray-200 bg-white shadow-xl dark:border-gray-700 dark:bg-[#232734]'>
            <div className='px-4 py-3'>
              <div className='flex items-center gap-3'>
                <Avatar src={user?.avatar_url} className='bg-gradient-to-tr from-[#31afff] to-[#1677ff]'>
                  {initials(user)}
                </Avatar>
                <div className='min-w-0'>
                  <div className='truncate text-sm font-semibold text-gray-900 dark:text-gray-100'>
                    {displayName(user)}
                  </div>
                  <div className='truncate text-xs text-gray-500 dark:text-gray-400'>{user?.email}</div>
                  <div className='mt-1 text-xs text-blue-600 dark:text-blue-400'>{roleLabel(user)}</div>
                </div>
              </div>
            </div>
            <Divider className='m-0' />
            {menu}
          </div>
        )}
      >
        <button
          type='button'
          aria-label='打开用户菜单'
          className={cls(
            'flex items-center gap-2 rounded-lg px-2 py-1.5 text-left transition-colors hover:bg-gray-100 dark:hover:bg-gray-800',
            sidebar ? 'w-full' : '',
          )}
        >
          <Avatar
            size={sidebar ? 32 : 34}
            src={user?.avatar_url}
            className='flex-shrink-0 bg-gradient-to-tr from-[#31afff] to-[#1677ff]'
          >
            {initials(user)}
          </Avatar>
          {!compact && (
            <span className='min-w-0 flex-1'>
              <span className='block truncate text-sm font-medium text-gray-800 dark:text-gray-100'>
                {displayName(user)}
              </span>
              {sidebar && (
                <span className='block truncate text-xs text-gray-500 dark:text-gray-400'>{roleLabel(user)}</span>
              )}
            </span>
          )}
          {!compact && <SettingOutlined className='text-xs text-gray-400' />}
        </button>
      </Dropdown>

      <Modal title='个人信息' open={profileOpen} footer={null} onCancel={() => setProfileOpen(false)}>
        <Descriptions column={1} bordered size='small'>
          <Descriptions.Item label='显示名称'>{displayName(user)}</Descriptions.Item>
          <Descriptions.Item label='企业邮箱'>{user?.email || '-'}</Descriptions.Item>
          <Descriptions.Item label='角色'>{roleLabel(user)}</Descriptions.Item>
          <Descriptions.Item label='账号状态'>{user?.status || '-'}</Descriptions.Item>
        </Descriptions>
      </Modal>
    </>
  );
}
