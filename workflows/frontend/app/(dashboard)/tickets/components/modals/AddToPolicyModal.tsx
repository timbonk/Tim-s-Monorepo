import { ChatMessage } from '../../types';
import { X } from 'lucide-react';
import React, { useEffect, useState } from 'react';

interface AddToPolicyModalProps {
  isOpen: boolean;
  onClose: () => void;
  conversation: ChatMessage[];
  existingPolicies: string[];
  onAddToPolicy: (policyName: string, conversation: ChatMessage[]) => void;
}

const AddToPolicyModal: React.FC<AddToPolicyModalProps> = ({
  isOpen,
  onClose,
  conversation,
  existingPolicies,
  onAddToPolicy,
}) => {
  const [selectedPolicy, setSelectedPolicy] = useState('');
  const [newPolicyName, setNewPolicyName] = useState('');

  useEffect(() => {
    const handleEscapeKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        onClose();
      }
    };

    document.addEventListener('keydown', handleEscapeKey);

    return () => {
      document.removeEventListener('keydown', handleEscapeKey);
    };
  }, [onClose]);

  if (!isOpen) return null;

  const handleSubmit = () => {
    const policyName = selectedPolicy === 'new' ? newPolicyName : selectedPolicy;
    onAddToPolicy(policyName, conversation);
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm">
      <div className="bg-background-secondary border border-border text-primary rounded-lg w-3/4 max-w-2xl p-6 shadow-xl">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-xl font-bold">Add to Policy</h2>
          <button
            onClick={onClose}
            className="text-secondary hover:text-primary focus:outline-none"
          >
            <X className="w-6 h-6" />
          </button>
        </div>
        <div className="mb-4">
          <label className="block mb-2">Select Policy:</label>
          <select
            className="w-full p-2 bg-background-color border border-border rounded text-primary"
            value={selectedPolicy}
            onChange={(e) => setSelectedPolicy(e.target.value)}
          >
            <option value="">Select a policy</option>
            {existingPolicies?.map((policy) => (
              <option key={policy} value={policy}>
                {policy}
              </option>
            ))}
            <option value="new">Create new policy</option>
          </select>
        </div>
        {selectedPolicy === 'new' && (
          <div className="mb-4">
            <label className="block mb-2">New Policy Name:</label>
            <input
              type="text"
              className="w-full p-2 bg-background-color border border-border rounded text-primary placeholder:text-placeholder"
              value={newPolicyName}
              onChange={(e) => setNewPolicyName(e.target.value)}
              placeholder="Enter new policy name"
            />
          </div>
        )}
        <div className="flex justify-end space-x-2">
          <button
            onClick={onClose}
            className="px-4 py-2 bg-background-color text-primary rounded border border-border hover:bg-hover"
          >
            Cancel
          </button>
          <button
            onClick={handleSubmit}
            className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-500 disabled:opacity-50 disabled:cursor-not-allowed"
            disabled={!selectedPolicy || (selectedPolicy === 'new' && !newPolicyName)}
          >
            Add to Policy
          </button>
        </div>
      </div>
    </div>
  );
};

export default AddToPolicyModal;
