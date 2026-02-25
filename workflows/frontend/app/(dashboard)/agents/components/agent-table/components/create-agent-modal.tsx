'use client';

import { AgentDetailFolders, AgentDetailFiles, AgentType } from '../../../types';
import { APP_ROUTES } from '@/app/routes';
import { Button } from '@/packages/ui/Button';
import { Card } from '@/components/ui/card';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog';
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from '@/components/ui/form';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { zodResolver } from '@hookform/resolvers/zod';
import { ChatBubbleIcon, SpeakerLoudIcon, MagicWandIcon } from '@radix-ui/react-icons';
import { useAtomValue } from 'jotai';
import { useRouter } from 'next/navigation';
import { useForm } from 'react-hook-form';
import * as z from 'zod';
import { useCreateAgent } from '../../../page.state';
import { useState } from 'react';
import { orgConfigsAtom } from '@/jotai/auth';
import { TicketMedium } from '@/app/(dashboard)/dashboard/types';
import { toast } from 'sonner';
import { Plus, Loader2 } from 'lucide-react';
import useGetFullName from '@/hooks/auth/useGetFullName';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { DropZone } from '@/components/ui/drop-zone';
import { ProgressBar } from '@/components/loaders/ProgressBar';

// Form Schema
const formSchema = z.object({
  name: z.string().min(2, {
    message: 'Name must be at least 2 characters.',
  }),
  description: z.string(),
  agent_type: z.nativeEnum(AgentType),
  documents: z.any().optional(),
});

type FormValues = z.infer<typeof formSchema> & { documents?: File[] };

// Agent Type Configuration
const agentTypeConfig = {
  [AgentType.CHAT]: {
    icon: ChatBubbleIcon,
    bgClass: 'bg-zinc-100 dark:bg-zinc-950/50',
    hoverClass: 'hover:bg-zinc-200 dark:hover:bg-zinc-900/60',
    selectedClass:
      'bg-gradient-to-br from-blue-100 to-blue-200 dark:from-blue-950/50 dark:to-blue-900/30 ring-2 ring-blue-500 dark:ring-1 dark:ring-blue-400',
    textClass:
      'text-zinc-700 dark:text-zinc-400 group-hover:text-blue-600 dark:group-hover:text-blue-400',
    selectedTextClass: 'text-blue-600 dark:text-blue-400',
    description: 'A conversational agent that can chat with users and answer questions',
  },
  [AgentType.VOICE]: {
    icon: SpeakerLoudIcon,
    bgClass: 'bg-zinc-100 dark:bg-zinc-950/50',
    hoverClass: 'hover:bg-zinc-200 dark:hover:bg-zinc-900/60',
    selectedClass:
      'bg-gradient-to-br from-orange-100 to-orange-200 dark:from-orange-950/50 dark:to-orange-900/30 ring-2 ring-orange-500 dark:ring-1 dark:ring-orange-500',
    textClass:
      'text-zinc-700 dark:text-zinc-400 group-hover:text-orange-600 dark:group-hover:text-orange-400',
    selectedTextClass: 'text-orange-600 dark:text-orange-400',
    description: 'A voice-enabled agent that can understand and respond to speech',
  },
  [AgentType.MULTI_MODAL]: {
    icon: MagicWandIcon,
    bgClass: 'bg-zinc-100 dark:bg-zinc-950/50',
    hoverClass: 'hover:bg-zinc-200 dark:hover:bg-zinc-900/60',
    selectedClass:
      'bg-gradient-to-br from-indigo-100 to-indigo-200 dark:from-indigo-950/50 dark:to-indigo-900/30 ring-2 ring-indigo-500 dark:ring-1 dark:ring-indigo-500',
    textClass:
      'text-zinc-700 dark:text-zinc-400 group-hover:text-indigo-600 dark:group-hover:text-indigo-400',
    selectedTextClass: 'text-indigo-600 dark:text-indigo-400',
    description: 'An agent that can be used for both Voice and Chat',
  },
  // [AgentType.REASONING]: {
  //     icon: MagicWandIcon,
  //     bgClass: "bg-zinc-100 dark:bg-zinc-950/50",
  //     hoverClass:
  //         "hover:bg-zinc-200 dark:hover:bg-gradient-to-br dark:hover:from-zinc-900/50 dark:hover:to-purple-900/20",
  //     selectedClass:
  //         "bg-gradient-to-br from-purple-100 to-purple-200 dark:from-purple-950/50 dark:to-purple-900/30 ring-2 ring-purple-500 dark:ring-1 dark:ring-purple-500",
  //     textClass: "text-zinc-700 dark:text-zinc-400 group-hover:text-purple-600 dark:group-hover:text-purple-400",
  //     selectedTextClass: "text-purple-600 dark:text-purple-400",
  //     description:
  //         "An advanced agent that can perform complex reasoning and problem-solving",
  // },
};

// Agent Type Card Component
interface AgentTypeCardProps {
  type: AgentType;
  isSelected: boolean;
  onClick: () => void;
}

const AgentTypeCard = ({ type, isSelected, onClick }: AgentTypeCardProps) => {
  const config = agentTypeConfig[type as keyof typeof agentTypeConfig];

  if (!config) return null;

  const getTypeLabel = (t: AgentType) =>
    t === AgentType.MULTI_MODAL
      ? 'Multi‑modal'
      : t === AgentType.VOICE
        ? 'Voice'
        : t === AgentType.CHAT
          ? 'Chat'
          : t.toString().toLowerCase();

  return (
    <Card
      className={`group p-6 h-44 w-full cursor-pointer transition-all ${config.bgClass} ${
        config.hoverClass
      } ${isSelected ? config.selectedClass : ''}`}
      onClick={onClick}
    >
      <div className="flex flex-col items-start h-full justify-between">
        <div
          className={`flex items-center gap-2 mb-3 ${
            isSelected ? config.selectedTextClass : config.textClass
          }`}
        >
          <config.icon className="w-5 h-5" />
          <div className="font-medium text-lg">{getTypeLabel(type)}</div>
        </div>
        <div
          className={`text-sm ${
            isSelected ? config.selectedTextClass : config.textClass
          } opacity-80`}
        >
          {config.description}
        </div>
      </div>
    </Card>
  );
};

// Agent Form Component
interface AgentFormProps {
  form: ReturnType<typeof useForm<FormValues>>;
  onSubmit: (values: FormValues) => Promise<void>;
  onCancel: () => void;
  isSubmitting: boolean;
}

const AgentForm = ({ form, onSubmit, onCancel, isSubmitting }: AgentFormProps) => {
  const orgConfigs = useAtomValue(orgConfigsAtom);
  const availableTicketMediums = orgConfigs?.ticket_mediums || [];

  return (
    <Form {...form}>
      <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-6">
        <FormField
          control={form.control}
          name="name"
          render={({ field }) => (
            <FormItem>
              <FormLabel className="mb-4">Name</FormLabel>
              <FormControl>
                <Input placeholder="My agent" {...field} />
              </FormControl>
              <FormMessage />
            </FormItem>
          )}
        />
        <FormField
          control={form.control}
          name="description"
          render={({ field }) => (
            <FormItem>
              <FormLabel className="mb-4">Description</FormLabel>
              <FormControl>
                <Textarea placeholder="Describe what your agent does..." {...field} />
              </FormControl>
              <FormMessage />
            </FormItem>
          )}
        />
        <FormField
          control={form.control}
          name="agent_type"
          render={({ field }) => (
            <FormItem>
              <FormLabel className="mb-4">Agent type</FormLabel>
              <div className="grid grid-cols-3 gap-4">
                {Object.values(AgentType)
                  .filter((type) => {
                    // Filter agent types based on available mediums
                    if (type === AgentType.CHAT) {
                      return availableTicketMediums.includes('chat' as TicketMedium);
                    } else if (type === AgentType.VOICE) {
                      return availableTicketMediums.includes('voice' as TicketMedium);
                    } else if (type === AgentType.MULTI_MODAL) {
                      // Expose multi-modal only when both mediums are enabled
                      return (
                        availableTicketMediums.includes('voice' as TicketMedium) &&
                        availableTicketMediums.includes('chat' as TicketMedium)
                      );
                    }
                    // For other types (like REASONING) that don't depend on mediums
                    return true;
                  })
                  .filter((type) => type in agentTypeConfig)
                  .map((type) => (
                    <AgentTypeCard
                      key={type}
                      type={type}
                      isSelected={field.value === type}
                      onClick={() => field.onChange(type)}
                    />
                  ))}
              </div>
              <FormMessage />
            </FormItem>
          )}
        />
        <FormField
          control={form.control}
          name="documents"
          render={({ field }) => (
            <FormItem>
              <FormLabel className="mb-4">Relevant documents</FormLabel>
              <DropZone
                files={field.value as File[]}
                onFilesChange={(files) => field.onChange(files)}
              />
              <FormMessage />
            </FormItem>
          )}
        />
        {form.formState.errors.root?.message && (
          <div className="text-red-500 text-sm">{form.formState.errors.root.message}</div>
        )}
        <div className="flex gap-4 justify-between">
          <Button type="button" variant="outline" onClick={onCancel} disabled={isSubmitting}>
            Cancel
          </Button>
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting ? 'Creating...' : 'Create agent'}
          </Button>
        </div>
      </form>
    </Form>
  );
};

// Main Modal Component
export const CreateAgentModal = () => {
  const router = useRouter();
  const createAgentMutation = useCreateAgent();
  const fullName = useGetFullName();
  const [isOpen, setIsOpen] = useState(false);
  const [isCreating, setIsCreating] = useState(false);
  const isMember = useIsMemberRole();

  const form = useForm<FormValues>({
    resolver: zodResolver(formSchema),
    defaultValues: {
      name: '',
      description: '',
      agent_type: AgentType.CHAT,
      documents: [],
    },
  });

  async function onSubmit(values: FormValues) {
    try {
      setIsCreating(true);
      const agent = await createAgentMutation.mutateAsync({
        agentType: values.agent_type,
        name: values.name,
        fullName: fullName,
        description: values.description,
        documents: values.documents ?? [],
      });

      setIsOpen(false);
      setIsCreating(false);
      form.reset(); // Reset form after successful creation
      if (agent.id && agent.id !== '') {
        toast.success('Agent successfully created');
        router.push(
          APP_ROUTES.AGENTS.DETAIL.TAB(
            AgentDetailFolders.POLICIES + '_' + AgentDetailFiles.RULES,
            agent.id,
          ),
        );
      } else {
        toast.error('Failed to create agent');
      }
    } catch (error) {
      console.error('Failed to create agent:', error);
      const errorMessage = error instanceof Error && error.message;
      if (errorMessage) {
        form.setError('root', {
          message: errorMessage,
          type: 'server',
        });
      }
      setIsCreating(false);
      toast.error('Failed to create agent');
    }
  }

  return (
    <Dialog
      open={isOpen}
      onOpenChange={(open) => {
        if (!isCreating) {
          setIsOpen(open);
        }
      }}
    >
      <DialogTrigger asChild>
        <Button className="h-7" size="sm" disabled={isMember} leftIcon={<Plus />}>
          Create agent
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-[800px]">
        <DialogHeader>
          <DialogTitle>{isCreating ? 'Creating agent...' : 'Create new agent'}</DialogTitle>
        </DialogHeader>
        {isCreating ? (
          <div className="space-y-6 py-8">
            <div className="flex flex-col items-center space-y-4">
              <Loader2 className="h-12 w-12 animate-spin text-muted-foreground" />
              <div className="text-center space-y-2">
                <p className="text-lg font-medium">Creating your agent</p>
                <p className="text-sm text-muted-foreground">
                  This may take a few minutes. Please don't close this window.
                </p>
              </div>
            </div>
            <div className="px-8">
              <ProgressBar
                duration={300000} // 5 minutes in milliseconds
                className="h-2"
                color="bg-primary"
              />
            </div>
            <div className="text-center">
              <p className="text-xs text-muted-foreground">
                Setting up agent configuration and processing documents...
              </p>
            </div>
          </div>
        ) : (
          <AgentForm
            form={form}
            onSubmit={onSubmit}
            onCancel={() => setIsOpen(false)}
            isSubmitting={createAgentMutation.isPending}
          />
        )}
      </DialogContent>
    </Dialog>
  );
};
