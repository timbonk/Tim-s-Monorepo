import React, { useState, useEffect } from 'react';
import { useRouter, usePathname, useSearchParams } from 'next/navigation';
import useIsLeastRole from './useIsLeastRole';
import { AuthRole } from '@/types/auth';
import { ProtectedRoute } from '@/components/loaders/ProtectedRoute';
import { Body, Heading4 } from '@/components/typography/brand';
import { useDebounceAccessToken } from './debounceAccessToken';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';

/**
 * Higher-order component that protects routes based on user role
 */
export const withProtectedRoute = (
  Component: React.ComponentType<any>,
  requiredRole: AuthRole,
  redirectPath?: string,
) => {
  return function ProtectedComponent(props: any) {
    const { isAuthorized, isLoading } = useProtectedRouteInternal(requiredRole, redirectPath);

    if (isLoading) {
      return <ProtectedRoute />;
    }

    if (!isAuthorized) {
      return (
        <div className="flex flex-col justify-center items-center h-screen">
          <Heading4>Access Denied</Heading4>
          <Body>Your current role does not have access to this page...</Body>
        </div>
      );
    }

    return <Component {...props} />;
  };
};

/**
 * Internal hook with improved return type for the HOC
 */
const useProtectedRouteInternal = (
  requiredRole: AuthRole,
  redirectPath: string = '/dashboard',
): { isAuthorized: boolean; isLoading: boolean } => {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const [isAuthorized, setIsAuthorized] = useState<boolean>(false);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  // Get the current token and debounce it
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken, 300);
  const [isTokenLoading, setIsTokenLoading] = useState<boolean>(true);

  // Track token loading state - only set loading to true if we're going from no token to having a token
  useEffect(() => {
    if (debouncedToken === accessToken) {
      setIsTokenLoading(false);
    } else if (!debouncedToken && accessToken) {
      setIsTokenLoading(true);
    }
  }, [debouncedToken, accessToken]);

  // Create a string representation of the full URL including search params
  const fullPath = searchParams.size > 0 ? `${pathname}?${searchParams.toString()}` : pathname;

  const hasRequiredRole = useIsLeastRole(requiredRole);
  const isInternalOwner = useIsLeastRole(AuthRole.INTERNAL_OWNER);

  useEffect((): void | (() => void) => {
    // Only set loading to true if we're actually loading the token
    if (isTokenLoading && !accessToken) {
      setIsLoading(true);
      return;
    }

    // Only set authorized to true immediately
    // For unauthorized, add a delay to allow for potential role updates
    // Always authorize internal owners, otherwise check required role
    if (isInternalOwner || hasRequiredRole === true) {
      setIsAuthorized(true);
      setIsLoading(false);
    } else if (hasRequiredRole === false) {
      // Add a delay before showing "Access Denied"
      const timer = setTimeout(() => {
        setIsAuthorized(false);
        setIsLoading(false);
      }, 500); // Give extra time for role to be properly determined

      return () => clearTimeout(timer);
    }
  }, [
    hasRequiredRole,
    isInternalOwner,
    router,
    redirectPath,
    fullPath,
    isTokenLoading,
    accessToken,
  ]);

  return { isAuthorized, isLoading };
};
