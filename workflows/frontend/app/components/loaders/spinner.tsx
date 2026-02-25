import React from 'react';
import Loading from '@/app/components/base/loading';

type Props = {
  loading?: boolean;
  className?: string;
  children?: React.ReactNode | string;
};

const Spinner: React.FC<Props> = ({ loading = false, children, className }) => {
  if (!loading) return null;

  return (
    <div className="flex justify-center items-center h-full">
      <Loading type="app" />
      {children}
    </div>
  );
};

export default Spinner;
