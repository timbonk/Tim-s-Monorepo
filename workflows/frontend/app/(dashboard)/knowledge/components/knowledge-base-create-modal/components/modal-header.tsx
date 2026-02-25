import { DialogHeader, DialogTitle, DialogDescription } from '@/components/ui/dialog';
import { Book } from 'lucide-react';

export const ModalHeader = () => {
  return (
    <DialogHeader>
      <div className="flex flex-col items-center gap-2">
        <div className="flex justify-start items-center space-x-4 w-full h-full rounded-lg">
          <div className="p-2 rounded-lg bg-primary/10">
            <Book className="h-6 w-6 text-primary" />
          </div>
          <DialogTitle className="text-2xl">Create Knowledge Base</DialogTitle>
        </div>
        <div>
          <DialogDescription className="text-base mt-1">
            A knowledge base is a collection of documents that your agent will use to answer
            questions.
          </DialogDescription>
          <DialogDescription className="text-base mt-1">
            You can attach one or more documents to a knowledge base.
          </DialogDescription>
        </div>
      </div>
    </DialogHeader>
  );
};
