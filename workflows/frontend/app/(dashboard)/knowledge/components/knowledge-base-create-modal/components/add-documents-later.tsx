import { Upload, FileText } from 'lucide-react';

export const AddDocumentsLater = () => {
  return (
    <div className="rounded-lg border border-dashed p-6 space-y-4">
      <div className="flex items-start gap-4">
        <div className="p-2 rounded-lg bg-muted/50">
          <Upload className="h-5 w-5 text-muted-foreground" />
        </div>
        <div className="space-y-1">
          <h4 className="text-sm font-medium leading-none">Add Documents Later</h4>
          <p className="text-sm text-muted-foreground">
            After creating your knowledge base, you can:
          </p>
          <ul className="text-sm text-muted-foreground space-y-1 mt-2">
            <li className="flex items-center gap-2">
              <FileText className="h-4 w-4" />
              Upload JSONL files with document data
            </li>
          </ul>
        </div>
      </div>
    </div>
  );
};
