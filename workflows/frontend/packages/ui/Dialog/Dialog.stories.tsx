import type { Meta, StoryObj } from '@storybook/react-vite';
import React from 'react';

import { Button } from '../Button/Button';
import { DialogResult, openConfirmationDialog } from './auxiliary';
import { Dialog } from './Dialog';

const meta = {
  title: 'UI/Dialog',
} satisfies Meta;

export default meta;
type Story = StoryObj<typeof meta>;

const standardFooter = (withClose: (children: React.ReactElement) => React.ReactElement) => (
  <>
    {withClose(<Button variant="outline">Cancel</Button>)}
    {withClose(<Button variant="default">Continue</Button>)}
  </>
);

export const Uncontrolled: Story = {
  render: () => (
    <Dialog
      trigger={<Button>Open dialog</Button>}
      title="Publish project"
      footer={standardFooter}
      content={
        <div>
          <p>
            This action will make the latest version available for your team. You can unpublish
            later from project settings.
          </p>
        </div>
      }
    />
  ),
};

export const Controlled: Story = {
  render: () => {
    const [open, setOpen] = React.useState(false);

    return (
      <Dialog
        open={open}
        onOpenChange={setOpen}
        trigger={<Button variant="default">Open controlled dialog</Button>}
        title="Reset filters"
        footer={standardFooter}
        content={
          <p>
            This clears your current filter set and refreshes the list. This cannot be undone, but
            you can apply filters again immediately.
          </p>
        }
      />
    );
  },
};

export const NonModal: Story = {
  render: () => (
    <Dialog
      modal={false}
      trigger={<Button>Open non-modal</Button>}
      title="Quick command palette"
      content={<p>Try interacting with surrounding content while this dialog stays open.</p>}
      footer={(closeDialog) => (
        <>
          {closeDialog(<Button variant="outline">Cancel</Button>)}
          <Button variant="default">Primary action</Button>
        </>
      )}
    />
  ),
};

export const WithoutTrigger: Story = {
  render: () => {
    const [open, setOpen] = React.useState(false);

    return (
      <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
        <Button onClick={() => setOpen(true)}>Open via external action</Button>
        <Dialog
          open={open}
          onOpenChange={setOpen}
          title="Dialog without trigger"
          footer={standardFooter}
          content={<p>The component supports usage without providing a trigger prop.</p>}
        />
      </div>
    );
  },
};

export const SizeVariants: Story = {
  render: () => (
    <div style={{ display: 'flex', gap: 12 }}>
      <Dialog
        trigger={<Button variant="outline">Open small</Button>}
        title="Small dialog"
        footer={standardFooter}
        content={
          <div style={{ width: 280 }}>
            <p>Compact layout for short confirmation content.</p>
          </div>
        }
      />
      <Dialog
        trigger={<Button>Open medium</Button>}
        title="Medium dialog"
        footer={standardFooter}
        content={
          <div style={{ width: 420 }}>
            <p>Balanced layout for common workflows and form snippets.</p>
          </div>
        }
      />
      <Dialog
        trigger={<Button variant="outline">Open large</Button>}
        title="Large dialog"
        footer={standardFooter}
        content={
          <div style={{ width: 640 }}>
            <p>
              Wider layout intended for denser content blocks, longer descriptions, and richer
              dialog interactions.
            </p>
          </div>
        }
      />
    </div>
  ),
};

export const VerticalScrollContent: Story = {
  render: () => (
    <Dialog
      trigger={<Button variant="outline">Open long content</Button>}
      title="Scrollable dialog content"
      content={
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {Array.from({ length: 24 }).map((_, index) => (
            <p key={index}>
              Section {index + 1}: This is intentionally long content to demonstrate vertical
              scrolling inside the dialog body once the container reaches max height.
            </p>
          ))}
        </div>
      }
      footer={(withClose) => (
        <>
          {withClose(<Button variant="outline">Close</Button>)}
          <Button variant="default">Save changes</Button>
        </>
      )}
    />
  ),
};

export const ConfirmationDialog: Story = {
  render: () => {
    const [result, setResult] = React.useState<string>('No result yet');

    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12, alignItems: 'flex-start' }}>
        <Button
          variant="default"
          onClick={async () => {
            const nextResult = await openConfirmationDialog({
              title: 'Delete project',
              content: (
                <p>This action permanently removes the project and all related resources.</p>
              ),
              footer: (closeDialog) => (
                <>
                  <Button variant="outline" onClick={() => closeDialog(DialogResult.cancel)}>
                    Cancel
                  </Button>
                  <Button variant="danger" onClick={() => closeDialog(DialogResult.confirm)}>
                    Delete
                  </Button>
                </>
              ),
            });

            setResult(nextResult ?? 'undefined');
          }}
        >
          Open confirmation dialog
        </Button>
        <p>Last result: {result}</p>
      </div>
    );
  },
};
