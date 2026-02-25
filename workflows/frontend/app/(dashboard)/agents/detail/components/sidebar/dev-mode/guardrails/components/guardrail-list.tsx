import { CreateGuardrailModal } from './create-guardrail-modal';
import { Guardrail, GuardrailHandleMethod } from '@/app/(dashboard)/agents/types';
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { cn } from '@/lib/utils';
import {
  Shield,
  Trash2,
  AlertTriangle,
  ChevronDown,
  ChevronRight,
  MoreVertical,
  ChevronLeft,
} from 'lucide-react';
import * as React from 'react';

interface GuardrailListProps {
  guardrails: Guardrail[];
  onHandleMethodChange: (id: string, method: GuardrailHandleMethod) => void;
  onToggleActive: (id: string) => void;
  onDelete: (id: string) => void;
}

const GuardrailTable = ({
  guardrails,
  isActive,
  onHandleMethodChange,
  onStatusChange,
  onDelete,
}: {
  guardrails: Guardrail[];
  isActive: boolean;
  onHandleMethodChange: (id: string, method: GuardrailHandleMethod) => void;
  onStatusChange: (guardrail: Guardrail) => void;
  onDelete: (id: string) => void;
}) => {
  const [currentPage, setCurrentPage] = React.useState(1);
  const itemsPerPage = 6;
  const totalPages = Math.ceil(guardrails.length / itemsPerPage);

  const paginatedGuardrails = guardrails.slice(
    (currentPage - 1) * itemsPerPage,
    currentPage * itemsPerPage,
  );

  if (guardrails.length === 0) {
    return (
      <div className="text-secondary text-sm py-4 text-center border border-dashed border-border rounded-lg">
        No {isActive ? 'active' : 'inactive'} guardrails
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <Table className="border-b border-border">
        <TableHeader>
          <TableRow className="border-b bg-background-secondary hover:bg-hover">
            <TableHead className="h-12 w-[20%]">Name</TableHead>
            <TableHead className="h-12 w-[55%]">Trigger</TableHead>
            <TableHead className="h-12 w-[20%]">Handle method</TableHead>
            <TableHead className="h-12 w-[5%]"></TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {paginatedGuardrails.map((guardrail) => (
            <GuardrailRow
              key={guardrail.id}
              guardrail={guardrail}
              isActive={isActive}
              onHandleMethodChange={onHandleMethodChange}
              onStatusChange={onStatusChange}
              onDelete={onDelete}
            />
          ))}
        </TableBody>
      </Table>

      {totalPages > 1 && (
        <div className="flex items-center justify-end gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => setCurrentPage((prev) => Math.max(1, prev - 1))}
            disabled={currentPage === 1}
            className="border-border hover:bg-hover"
          >
            <ChevronLeft className="h-4 w-4" />
          </Button>
          <span className="text-sm text-secondary">
            Page {currentPage} of {totalPages}
          </span>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setCurrentPage((prev) => Math.min(totalPages, prev + 1))}
            disabled={currentPage === totalPages}
            className="border-border hover:bg-hover"
          >
            <ChevronRight className="h-4 w-4" />
          </Button>
        </div>
      )}
    </div>
  );
};

interface StatusChangeDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  selectedGuardrail: Guardrail | null;
  onConfirm: () => void;
}

const StatusChangeDialog = ({
  open,
  onOpenChange,
  selectedGuardrail,
  onConfirm,
}: StatusChangeDialogProps) => {
  return (
    <AlertDialog open={open} onOpenChange={onOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Change guardrail status</AlertDialogTitle>
          <AlertDialogDescription>
            Are you sure you want to make this guardrail
            {selectedGuardrail?.enabled ? ' inactive' : ' active'}? This will change how the
            guardrail behaves when triggered.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Cancel</AlertDialogCancel>
          <AlertDialogAction onClick={onConfirm}>Continue</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
};

interface HandleMethodSelectProps {
  value: GuardrailHandleMethod;
  onValueChange: (value: GuardrailHandleMethod) => void;
}

const HandleMethodSelect = ({ value, onValueChange }: HandleMethodSelectProps) => {
  return (
    <Select value={value} onValueChange={(value) => onValueChange(value as GuardrailHandleMethod)}>
      <SelectTrigger className="w-36 bg-background-secondary border-border">
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        <SelectItem value="transfer">Transfer</SelectItem>
        <SelectItem value="retry">Fix & Continue</SelectItem>
      </SelectContent>
    </Select>
  );
};

interface DeleteGuardrailDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: () => void;
  guardrailName: string;
}

const DeleteGuardrailDialog = ({
  open,
  onOpenChange,
  onConfirm,
  guardrailName,
}: DeleteGuardrailDialogProps) => {
  return (
    <AlertDialog open={open} onOpenChange={onOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Delete Guardrail</AlertDialogTitle>
          <AlertDialogDescription>
            Are you sure you want to delete the guardrail &quot;{guardrailName}
            &quot;? This action cannot be undone.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Cancel</AlertDialogCancel>
          <AlertDialogAction onClick={onConfirm} className="bg-red-500 hover:bg-red-600">
            Delete
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
};

interface GuardrailActionsProps {
  isActive: boolean;
  onStatusChange: () => void;
  onDelete: () => void;
  guardrailName: string;
}

const GuardrailActions = ({
  isActive,
  onStatusChange,
  onDelete,
  guardrailName,
  guardrail,
}: GuardrailActionsProps & { guardrailName: string; guardrail: Guardrail }) => {
  const [showDeleteDialog, setShowDeleteDialog] = React.useState(false);
  const [showEditDialog, setShowEditDialog] = React.useState(false);

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="ghost" size="icon" className="h-8 w-8 text-secondary hover:text-primary">
            <MoreVertical className="h-4 w-4" />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          <DropdownMenuItem onClick={onStatusChange}>
            {isActive ? 'Make inactive' : 'Make active'}
          </DropdownMenuItem>
          <DropdownMenuItem onClick={() => setShowEditDialog(true)}>Edit</DropdownMenuItem>
          <DropdownMenuItem
            onClick={() => setShowDeleteDialog(true)}
            className="text-red-600 dark:text-red-400 hover:text-red-700 dark:hover:text-red-300"
          >
            Delete
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>

      <DeleteGuardrailDialog
        open={showDeleteDialog}
        onOpenChange={setShowDeleteDialog}
        onConfirm={() => {
          onDelete();
          setShowDeleteDialog(false);
        }}
        guardrailName={guardrailName}
      />

      <CreateGuardrailModal
        open={showEditDialog}
        onOpenChange={setShowEditDialog}
        guardrail={guardrail}
      />
    </>
  );
};

const GuardrailRow = ({
  guardrail,
  isActive,
  onHandleMethodChange,
  onStatusChange,
  onDelete,
}: {
  guardrail: Guardrail;
  isActive: boolean;
  onHandleMethodChange: (id: string, method: GuardrailHandleMethod) => void;
  onStatusChange: (guardrail: Guardrail) => void;
  onDelete: (id: string) => void;
}) => {
  return (
    <TableRow
      key={guardrail.id}
      className={cn(
        'transition-colors',
        isActive ? 'hover:bg-yellow-500/5' : 'hover:bg-hover opacity-75',
      )}
    >
      <TableCell>
        <div className="flex items-center gap-2">
          <span>{guardrail.name}</span>
        </div>
      </TableCell>
      <TableCell className="text-sm text-secondary">{guardrail.trigger}</TableCell>
      <TableCell>
        <div className="flex items-center gap-2">
          <HandleMethodSelect
            value={guardrail.handle_method}
            onValueChange={(value) => onHandleMethodChange(guardrail.id, value)}
          />
        </div>
      </TableCell>
      <TableCell className="w-[50px]">
        <GuardrailActions
          isActive={isActive}
          onStatusChange={() => onStatusChange(guardrail)}
          onDelete={() => onDelete(guardrail.id)}
          guardrailName={guardrail.name}
          guardrail={guardrail}
        />
      </TableCell>
    </TableRow>
  );
};

export const GuardrailList = ({
  guardrails,
  onHandleMethodChange,
  onToggleActive,
  onDelete,
}: GuardrailListProps) => {
  const activeGuardrails = guardrails.filter((g) => g.enabled);
  const inactiveGuardrails = guardrails.filter((g) => !g.enabled);
  const [showStatusDialog, setShowStatusDialog] = React.useState(false);
  const [selectedGuardrail, setSelectedGuardrail] = React.useState<Guardrail | null>(null);

  const handleStatusChange = (guardrail: Guardrail) => {
    setSelectedGuardrail(guardrail);
    setShowStatusDialog(true);
  };

  const confirmStatusChange = () => {
    if (selectedGuardrail) {
      onToggleActive(selectedGuardrail.id);
    }
    setShowStatusDialog(false);
    setSelectedGuardrail(null);
  };

  return (
    <>
      <div className="space-y-8">
        <div>
          <div className="flex items-center gap-2 mb-4">
            <div className="h-2 w-2 rounded-full bg-green-500" />
            <span className="font-medium text-lg">Active guardrails</span>
          </div>
          <GuardrailTable
            guardrails={activeGuardrails}
            isActive={true}
            onHandleMethodChange={onHandleMethodChange}
            onStatusChange={handleStatusChange}
            onDelete={onDelete}
          />
        </div>

        <div>
          <div className="flex items-center gap-2 mb-4">
            <div className="h-2 w-2 rounded-full bg-secondary dark:bg-neutral-500" />
            <span className="font-medium text-lg">Inactive guardrails</span>
          </div>
          <GuardrailTable
            guardrails={inactiveGuardrails}
            isActive={false}
            onHandleMethodChange={onHandleMethodChange}
            onStatusChange={handleStatusChange}
            onDelete={onDelete}
          />
        </div>
      </div>

      <StatusChangeDialog
        open={showStatusDialog}
        onOpenChange={setShowStatusDialog}
        selectedGuardrail={selectedGuardrail}
        onConfirm={confirmStatusChange}
      />
    </>
  );
};
