import { ReactNode } from 'react';

type AuthShellProps = {
  title: string;
  description?: string;
  children: ReactNode;
  supportHint?: string;
};

export default function AuthShell({ title, description, children, supportHint }: AuthShellProps) {
  return (
    <main className='relative flex min-h-screen overflow-x-hidden overflow-y-auto bg-[#f5f8fc] px-4 py-6 text-[#111827] dark:bg-[#111217] dark:text-gray-100 sm:px-8 lg:px-12'>
      <div className='pointer-events-none absolute -left-24 -top-24 h-80 w-80 rounded-full bg-blue-200/30 blur-3xl dark:bg-blue-900/20' />
      <div className='pointer-events-none absolute -bottom-32 right-0 h-96 w-96 rounded-full bg-indigo-200/30 blur-3xl dark:bg-indigo-900/20' />
      <div className='relative mx-auto flex w-full max-w-[1440px] overflow-hidden rounded-3xl border border-white/70 bg-white/50 shadow-2xl shadow-slate-200/50 backdrop-blur-sm dark:border-gray-800 dark:bg-gray-900/40 dark:shadow-black/20'>
        <section className='relative hidden w-[42%] flex-col justify-between overflow-hidden bg-gradient-to-br from-[#0f4cbd] via-[#2563eb] to-[#4f46e5] p-12 text-white lg:flex'>
          <div className='pointer-events-none absolute inset-0 opacity-20'>
            <div className='absolute -right-20 top-16 h-64 w-64 rounded-full border border-white/60' />
            <div className='absolute -bottom-20 -left-12 h-72 w-72 rounded-full border border-white/40' />
            <div className='absolute left-20 top-1/2 h-2 w-2 rounded-full bg-white shadow-[0_0_0_12px_rgba(255,255,255,0.12),0_0_0_28px_rgba(255,255,255,0.08)]' />
            <div className='absolute right-24 top-1/3 h-2 w-2 rounded-full bg-white shadow-[0_0_0_12px_rgba(255,255,255,0.12),0_0_0_28px_rgba(255,255,255,0.08)]' />
          </div>
          <div className='relative'>
            {/* Use a native image on the auth shell. Next 13's Image component
                emits the React 18.3-only `fetchPriority` prop, which produces a
                console error during the first hydration pass and makes the
                login page appear to flash in development. */}
            <img
              src='/logo_zh_latest.png'
              alt='DB-GPT'
              width={180}
              height={42}
              className='h-auto w-[180px] brightness-0 invert'
            />
            <h1 className='mt-20 max-w-md text-4xl font-semibold leading-tight tracking-tight'>
              企业级智能数据分析平台
            </h1>
            <p className='mt-5 max-w-md text-base leading-7 text-blue-100'>
              连接数据、知识与智能应用，让团队更快地获得可信答案。
            </p>
            <div className='mt-10 flex flex-wrap gap-3 text-sm text-blue-50'>
              <span className='rounded-full border border-white/25 bg-white/10 px-4 py-2'>数据问答</span>
              <span className='rounded-full border border-white/25 bg-white/10 px-4 py-2'>知识库分析</span>
              <span className='rounded-full border border-white/25 bg-white/10 px-4 py-2'>智能应用构建</span>
            </div>
          </div>
          <p className='relative text-xs text-blue-100/80'>DB-GPT · 仅限受邀企业用户访问</p>
        </section>
        <section className='flex flex-1 items-center justify-center px-2 py-8 sm:px-8 lg:px-12'>
          <div className='w-full max-w-[440px] rounded-2xl border border-[#e2e8f0] bg-white p-7 shadow-xl shadow-slate-200/60 dark:border-gray-700 dark:bg-[#1b1d24] dark:shadow-black/20 sm:p-8'>
            <div className='mb-7'>
              <div className='mb-2 text-sm font-medium text-blue-600 dark:text-blue-400'>DB-GPT</div>
              <h2 className='text-2xl font-semibold tracking-tight'>{title}</h2>
              {description && <p className='mt-2 text-sm leading-6 text-slate-500 dark:text-gray-400'>{description}</p>}
            </div>
            {children}
            {supportHint && <p className='mt-5 text-center text-xs text-slate-400 dark:text-gray-500'>{supportHint}</p>}
          </div>
        </section>
      </div>
    </main>
  );
}
