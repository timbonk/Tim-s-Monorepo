'use client';

import React, { useState } from 'react';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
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
import { Button } from '@/components/ui/button';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import * as z from 'zod';
import { Plus, Loader2 } from 'lucide-react';
import { useAtomValue, useSetAtom } from 'jotai';
import { selectedAgentAtom } from '@/jotai/agents';
import { updateAgent } from '@/app/(dashboard)/agents/actions';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { useDebounceAccessToken } from '@/hooks/auth/debounceAccessToken';
import { toast } from 'sonner';
import { ExecutableCode } from '@/app/(dashboard)/agents/types';
import {
  DEFAULT_CODE_BLOCK_CODE_TEMPLATE,
  DEFAULT_JSON_SCHEMA_TEMPLATE,
} from '@/app/(dashboard)/agents/constants';
import { BodySmall } from '@/components/typography/brand';
import { isSnakeCase } from '@/lib/strings/isSnakeCase';

// Form Schema
const formSchema = z.object({
  name: z
    .string()
    .min(1, 'Name is required')
    .min(2, 'Name must be at least 2 characters')
    .max(50, 'Name must be less than 50 characters')
    .refine(isSnakeCase, 'Name must be snake_case (e.g., get_user_info)'),
  description: z.string().max(200, 'Description must be less than 200 characters').optional(),
  defaultAssistantMessage: z
    .string()
    .min(1, 'Default assistant message is required')
    .min(5, 'Default assistant message must be at least 5 characters')
    .max(1000, 'Default assistant message must be less than 1000 characters'),
});

type FormValues = z.infer<typeof formSchema>;

interface CreateCodeBlockDialogProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  onCodeBlockCreated: (codeBlockName: string) => void;
}

export const CreateCodeBlockDialog = ({
  isOpen,
  onOpenChange,
  onCodeBlockCreated,
}: CreateCodeBlockDialogProps) => {
  const [isSubmitting, setIsSubmitting] = useState(false);
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const setSelectedAgent = useSetAtom(selectedAgentAtom);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);

  const form = useForm<FormValues>({
    resolver: zodResolver(formSchema),
    defaultValues: {
      name: '',
      description: undefined,
      defaultAssistantMessage: '',
    },
  });

  const onSubmit = async (values: FormValues) => {
    if (!selectedAgent || !debouncedToken) {
      toast.error('No agent selected or access token missing');
      return;
    }

    // Check if a code block with this name already exists
    const existingCodeBlocks = selectedAgent.executable_code_blocks || [];
    const nameExists = existingCodeBlocks.some(
      (block) => block.name.toLowerCase() === values.name.toLowerCase(),
    );

    if (nameExists) {
      form.setError('name', {
        type: 'manual',
        message: 'A shared code with this name already exists',
      });
      return;
    }

    setIsSubmitting(true);

    try {
      // Create the new code block with custom assistant message
      const customCodeTemplate = DEFAULT_CODE_BLOCK_CODE_TEMPLATE.replace(
        'assistant_message: str = ""',
        `assistant_message: str = ${JSON.stringify(values.defaultAssistantMessage)}`,
      );

      const newCodeBlock: ExecutableCode = {
        name: values.name,
        description: values.description ?? '',
        code: customCodeTemplate,
        input_schema: DEFAULT_JSON_SCHEMA_TEMPLATE,
        is_active: true,
        timeout_ms: 30000, // 30 seconds default timeout
      };

      // Update the agent with the new code block
      const updatedAgent = {
        ...selectedAgent,
        executable_code_blocks: [...existingCodeBlocks, newCodeBlock],
      };

      // Save to backend
      const savedAgent = await updateAgent(
        debouncedToken,
        selectedAgent.agent_template.name,
        updatedAgent,
        true,
      );

      // Update the selected agent state
      setSelectedAgent(savedAgent);

      // Show success message
      toast.success(`Shared code "${values.name}" created successfully`);

      // Reset form and close dialog
      form.reset();
      onOpenChange(false);

      // Notify parent component to insert the action
      onCodeBlockCreated(values.name);
    } catch (error) {
      console.error('Error creating shared code:', error);
      toast.error('Failed to create shared code. Please try again.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleCancel = () => {
    form.reset();
    onOpenChange(false);
  };

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[500px]">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">Create Shared Code</DialogTitle>
          <BodySmall isSecondary={true}>
            Start a new shared code that can be used in your agent's policies.
          </BodySmall>
        </DialogHeader>

        <Form {...form}>
          <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
            <FormField
              control={form.control}
              name="name"
              render={({ field }) => (
                <FormItem>
                  <FormLabel className="text-foreground">Shared Code Name *</FormLabel>
                  <FormControl>
                    <Input placeholder="e.g., get_user_info" {...field} disabled={isSubmitting} />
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
                  <FormLabel className="text-foreground">Description</FormLabel>
                  <FormControl>
                    <Textarea
                      placeholder="Describe what this shared code does..."
                      className="min-h-[80px]"
                      {...field}
                      disabled={isSubmitting}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            <FormField
              control={form.control}
              name="defaultAssistantMessage"
              render={({ field }) => (
                <FormItem>
                  <FormLabel className="text-foreground">Default Assistant Message *</FormLabel>
                  <FormControl>
                    <Textarea
                      placeholder="What should the assistant say when this shared code is executed?"
                      className="min-h-[80px]"
                      {...field}
                      disabled={isSubmitting}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            <div className="flex justify-end gap-2 pt-4">
              <Button
                type="button"
                variant="outline"
                onClick={handleCancel}
                disabled={isSubmitting}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={isSubmitting}>
                {isSubmitting ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    Creating...
                  </>
                ) : (
                  <>
                    <Plus className="mr-2 h-4 w-4" />
                    Create Shared Code
                  </>
                )}
              </Button>
            </div>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  );
};
