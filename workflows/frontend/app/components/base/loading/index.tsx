import React from 'react';
import { ClipLoader } from 'react-spinners';

type ILoadingProps = {
  type?: 'area' | 'app';
};

const Loading = ({ type = 'area' }: ILoadingProps = { type: 'area' }) => {
  return (
    <div className={`flex w-full justify-center items-center ${type === 'app' ? 'h-full' : ''}`}>
      <ClipLoader color="#123abc" loading={true} size={50} />
    </div>
  );
};

export default Loading;
