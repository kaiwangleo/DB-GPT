import AuthShell from '@/new-components/auth/AuthShell';
import { Button } from 'antd';
import { useRouter } from 'next/router';

export default function AccessDeniedPage() {
  const router = useRouter();
  return (
    <AuthShell title='无权限' description='当前账号没有访问此页面或操作的权限。'>
      <Button type='primary' block className='h-11 rounded-lg' onClick={() => router.back()}>
        返回上一页
      </Button>
    </AuthShell>
  );
}
