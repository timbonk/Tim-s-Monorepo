import Spinner from '@/app/components/loaders/spinner';
import PageContainer from '../containers/PageContainer';

export const ProtectedRoute = () => {
  return (
    <PageContainer>
      <div className="flex justify-center items-center h-full w-full p-8">
        <Spinner />
      </div>
    </PageContainer>
  );
};
