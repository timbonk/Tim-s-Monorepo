'use client';

import { useAuthInfo } from '@propelauth/react';
import { useRouter } from 'next/navigation';
import { useEffect } from 'react';

import Loading from './components/base/loading';

const Home = () => {
  const { loading, isLoggedIn } = useAuthInfo();
  const router = useRouter();

  useEffect(() => {
    if (!loading && isLoggedIn) {
      router.push('/dashboard');
    }
  }, [loading, isLoggedIn, router]);

  return (
    <div className="flex justify-center items-center h-screen">
      <Loading type="app" />
    </div>
  );
};

export default Home;
