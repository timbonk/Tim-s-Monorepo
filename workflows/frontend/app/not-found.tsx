'use client';

import { useEffect } from 'react';
import { useRouter } from 'next/navigation';

const NotFound = () => {
  const router = useRouter();

  useEffect(() => {
    const redirectTimer = setTimeout(() => {
      router.push('/dashboard');
    }, 3000);

    return () => clearTimeout(redirectTimer);
  }, [router]);

  return (
    <div className="flex flex-col items-center justify-center min-h-screen">
      <div className="flex">
        <h1 className="text-xl font-semibold">404</h1>
        <h1 className="ml-2 mr-2 mt-0.5 text-gray-600">|</h1>
        <h1 className="text-xl font-semibold">This page could not be found</h1>
      </div>
      <p className="mt-2 text-gray-600 animate-pulse">Redirecting to dashboard...</p>
    </div>
  );
};

export default NotFound;
