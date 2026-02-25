'use client';

import { AddDocumentsLater } from './components/add-documents-later';
import { DescriptionInput } from './components/modal-description';
import { ModalHeader } from './components/modal-header';
import { NameInput } from './components/name-input';
import { Button } from '@/components/ui/button';
import { Button as UIButton } from '@/packages/ui/Button';
import { Dialog, DialogContent, DialogTrigger } from '@/components/ui/dialog';
import { Separator } from '@/components/ui/separator';
import { cn } from '@/lib/utils';
import { Plus } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useCreateKnowledgeBase } from '../../page.state';
import { useSearchParams, useRouter } from 'next/navigation';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';

// Main component
export const CreateKnowledgeBaseModal = () => {
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [isOpen, setIsOpen] = useState(false);
  const isMember = useIsMemberRole();
  const { mutateAsync: createKnowledgeBase, isPending } = useCreateKnowledgeBase();

  const router = useRouter();
  const searchParams = useSearchParams();

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();

    try {
      if (!name.trim()) {
        throw new Error('Name is required');
      }

      await createKnowledgeBase({
        name: name.trim(),
        description: description.trim(),
      });

      // Reset form
      setName('');
      setDescription('');
      setIsOpen(false);
    } catch (error) {
      console.error('Error creating knowledge base:', error);
    }
  }

  // Check for the open param in URL
  useEffect(() => {
    const shouldOpen = searchParams.get('isOpenCreate') === 'true';
    if (shouldOpen) {
      setTimeout(() => {
        setIsOpen(true);

        // Clean up URL after opening
        const newUrl = window.location.pathname;
        window.history.replaceState(
          { ...window.history.state, as: newUrl, url: newUrl },
          '',
          newUrl,
        );
      }, 1000);
      setIsOpen(true);
    }
  }, [searchParams, router]);

  return (
    <Dialog open={isOpen} onOpenChange={setIsOpen}>
      <DialogTrigger asChild>
        <UIButton className="h-7" size="sm" leftIcon={<Plus />} disabled={isPending || isMember}>
          {isPending ? 'Creating...' : 'Create knowledge base'}
        </UIButton>
      </DialogTrigger>
      <DialogContent className="sm:max-w-[700px]">
        <ModalHeader />

        <form onSubmit={handleSubmit} className="space-y-6 pt-6">
          <div className="space-y-4">
            <NameInput value={name} onChange={setName} />
            <DescriptionInput value={description} onChange={setDescription} />
          </div>

          <Separator className="my-6" />

          <AddDocumentsLater />

          <div className="flex justify-end gap-3 pt-4">
            <Button
              type="button"
              variant="outline"
              onClick={() => setIsOpen(false)}
              className={cn('h-11', isPending && 'pointer-events-none opacity-50')}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={!name.trim() || isPending || isMember} className="h-11">
              {isPending ? (
                <span className="flex items-center gap-2">
                  <div className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" />
                  Creating...
                </span>
              ) : (
                'Create knowledge base'
              )}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
};
