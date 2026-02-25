import { Agent, GuardrailHandleMethod, type Guardrail } from '@/app/(dashboard)/agents/types';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Separator } from '@/components/ui/separator';
import { Switch } from '@/components/ui/switch';
import { Textarea } from '@/components/ui/textarea';
import { selectedAgentAtom } from '@/jotai/agents';
import { useAtom } from 'jotai';
import { AlertCircle, ArrowRightLeft, Plus, RefreshCw } from 'lucide-react';
import { useEffect, useState } from 'react';
import { v4 as uuidv4 } from 'uuid';

interface CreateGuardrailModalProps {
  guardrail?: Guardrail;
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  trigger?: React.ReactNode;
}

export const CreateGuardrailModal = ({
  guardrail: initialGuardrail,
  open: controlledOpen,
  onOpenChange: controlledOnOpenChange,
  trigger,
}: CreateGuardrailModalProps) => {
  const [uncontrolledOpen, setUncontrolledOpen] = useState(false);

  const isControlled = controlledOpen !== undefined;
  const open = isControlled ? controlledOpen : uncontrolledOpen;
  const onOpenChange = isControlled ? controlledOnOpenChange : setUncontrolledOpen;

  const defaultGuardrail = {
    id: uuidv4(),
    name: '',
    trigger: '',
    handle_method: GuardrailHandleMethod.TRANSFER,
    enabled: true,
  };

  const [currentGuardrail, setCurrentGuardrail] = useState<Guardrail>(
    initialGuardrail || defaultGuardrail,
  );

  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);

  useEffect(() => {
    if (!open) {
      setCurrentGuardrail(initialGuardrail || defaultGuardrail);
    } else if (initialGuardrail) {
      setCurrentGuardrail(initialGuardrail);
    }
  }, [open]);

  if (!selectedAgent) return null;

  function handleSaveGuardrail() {
    if (!selectedAgent) return;

    const existingGuardrail = selectedAgent?.guardrails?.find((g) => g.id === currentGuardrail.id);
    const updatedGuardrails = existingGuardrail
      ? selectedAgent?.guardrails?.map((g) => (g.id === currentGuardrail.id ? currentGuardrail : g))
      : [...selectedAgent?.guardrails, currentGuardrail];

    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        guardrails: updatedGuardrails,
      };
    });
    onOpenChange?.(false);
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(newOpen) => {
        onOpenChange?.(newOpen);
      }}
    >
      {trigger && <DialogTrigger asChild>{trigger}</DialogTrigger>}

      <GuardrailDialogContent
        currentGuardrail={currentGuardrail}
        setCurrentGuardrail={setCurrentGuardrail}
        onClose={() => onOpenChange?.(false)}
        handleSaveGuardrail={handleSaveGuardrail}
      />
    </Dialog>
  );
};

// Handle Method Card Component
interface HandleMethodCardProps {
  isSelected: boolean;
  icon: React.ReactNode;
  title: string;
  description: string;
  accentColor: string;
  onClick: () => void;
}

const HandleMethodCard = ({
  isSelected,
  icon,
  title,
  description,
  accentColor,
  onClick,
}: HandleMethodCardProps) => {
  const bgClass =
    accentColor === 'purple'
      ? 'border-purple-500 bg-purple-500/5'
      : 'border-teal-500 bg-teal-500/5';
  const neutralBgClass =
    accentColor === 'purple'
      ? 'border-border hover:border-purple-500/50'
      : 'border-border hover:border-teal-500/50';

  const iconClass = accentColor === 'purple' ? 'text-purple-500' : 'text-teal-500';

  return (
    <div
      className={`p-4 rounded-lg border cursor-pointer transition-all ${
        isSelected ? bgClass : neutralBgClass
      }`}
      onClick={onClick}
    >
      <div className="flex items-center gap-2 mb-2">
        <div className={`h-5 w-5 ${iconClass}`}>{icon}</div>
        <span className="font-medium">{title}</span>
      </div>
      <p className="text-sm text-secondary">{description}</p>
    </div>
  );
};

// Form Field Components
interface FormFieldProps {
  label: string;
  htmlFor: string;
  tooltip?: string;
  children: React.ReactNode;
  helperText?: string;
}

const FormField = ({ label, htmlFor, tooltip, children, helperText }: FormFieldProps) => {
  return (
    <div className="grid gap-2">
      <div className="flex items-center gap-2">
        <Label htmlFor={htmlFor} className="text-sm font-medium">
          {label}
        </Label>
        {tooltip && (
          <div className="relative group">
            <AlertCircle className="h-4 w-4 text-secondary" />
            <div className="absolute bottom-full mb-2 hidden group-hover:block w-64 p-2 bg-background-secondary rounded-md text-xs">
              {tooltip}
            </div>
          </div>
        )}
      </div>
      {children}
      {helperText && <p className="text-xs text-secondary">{helperText}</p>}
    </div>
  );
};

// Status Toggle Component
interface StatusToggleProps {
  isActive: boolean;
  onToggle: (checked: boolean) => void;
}

const StatusToggle = ({ isActive, onToggle }: StatusToggleProps) => {
  return (
    <div className="flex items-center justify-between border-border">
      <div className="space-y-0.5">
        <Label className="text-sm font-medium">Guardrail Status</Label>
        <p className="text-sm text-secondary">Enable or disable this guardrail</p>
      </div>
      <div className="flex items-center gap-3">
        <span className="text-sm text-secondary">{isActive ? 'Active' : 'Inactive'}</span>
        <Switch checked={isActive} onCheckedChange={onToggle} />
      </div>
    </div>
  );
};

// Dialog Footer Component
interface DialogActionsProps {
  onClose: () => void;
  onSave: () => void;
  isDisabled: boolean;
}

const DialogActions = ({ onClose, onSave, isDisabled }: DialogActionsProps) => {
  return (
    <DialogFooter>
      <div className="flex gap-4 justify-end">
        <Button
          variant="outline"
          onClick={onClose}
          className="border-border hover:bg-hover text-primary"
        >
          Cancel
        </Button>
        <Button onClick={onSave} disabled={isDisabled}>
          Save Changes
        </Button>
      </div>
    </DialogFooter>
  );
};

// Main Dialog Content Component
const GuardrailDialogContent = ({
  currentGuardrail,
  setCurrentGuardrail,
  onClose,
  handleSaveGuardrail,
}: {
  currentGuardrail: Guardrail;
  setCurrentGuardrail: (guardrail: Guardrail) => void;
  onClose: () => void;
  handleSaveGuardrail: () => void;
}) => {
  return (
    <DialogContent className="sm:max-w-[600px] bg-background-secondary text-primary border-border/60">
      <DialogHeader>
        <DialogTitle className="text-xl">Configure Guardrail</DialogTitle>
        <DialogDescription className="text-secondary">
          Guardrails help protect your agent by monitoring and controlling its behavior
        </DialogDescription>
      </DialogHeader>

      <div className="grid gap-6 py-4">
        {/* Handle Method Selection Cards */}
        <div className="grid grid-cols-2 gap-4">
          <HandleMethodCard
            isSelected={currentGuardrail.handle_method === GuardrailHandleMethod.TRANSFER}
            icon={<ArrowRightLeft />}
            title="Transfer"
            description="Immediately transfers the conversation to a human agent when triggered"
            accentColor="purple"
            onClick={() =>
              setCurrentGuardrail({
                ...currentGuardrail,
                handle_method: GuardrailHandleMethod.TRANSFER,
              })
            }
          />
          <HandleMethodCard
            isSelected={currentGuardrail.handle_method === GuardrailHandleMethod.RETRY}
            icon={<RefreshCw />}
            title="Fix & Continue"
            description="Fixes problematic content and continues the conversation normally"
            accentColor="teal"
            onClick={() =>
              setCurrentGuardrail({
                ...currentGuardrail,
                handle_method: GuardrailHandleMethod.RETRY,
              })
            }
          />
        </div>

        {/* Form Fields */}
        <FormField label="Guardrail Name" htmlFor="name">
          <Input
            id="name"
            value={currentGuardrail.name}
            onChange={(e) =>
              setCurrentGuardrail({
                ...currentGuardrail,
                name: e.target.value,
              })
            }
            className="bg-background-secondary border-border"
            placeholder="e.g., No Personal Information"
          />
        </FormField>

        <FormField
          label="Trigger Condition"
          htmlFor="trigger"
          tooltip="Specify the condition that will activate this guardrail. Be specific and clear about what content or behavior should trigger it."
          helperText='Example: "Trigger when the response contains personal information like email addresses, phone numbers, or physical addresses"'
        >
          <Textarea
            id="trigger"
            value={currentGuardrail.trigger}
            onChange={(e) =>
              setCurrentGuardrail({
                ...currentGuardrail,
                trigger: e.target.value,
              })
            }
            className="bg-background-secondary border-border min-h-[100px]"
            placeholder="Describe what should trigger this guardrail..."
          />
        </FormField>

        <Separator />

        <StatusToggle
          isActive={currentGuardrail.enabled}
          onToggle={(checked) => setCurrentGuardrail({ ...currentGuardrail, enabled: checked })}
        />
      </div>

      <DialogActions
        onClose={onClose}
        onSave={handleSaveGuardrail}
        isDisabled={!currentGuardrail.name || !currentGuardrail.trigger}
      />
    </DialogContent>
  );
};

export const AddGuardrailButton = () => {
  return (
    <CreateGuardrailModal
      trigger={
        <Button className="gap-2">
          <Plus className="h-4 w-4" />
          Add guardrail
        </Button>
      }
    />
  );
};
