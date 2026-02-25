import logo from '../../../../../public/logo.svg';
import { ChatMessage } from '../../types';
import { X, User, Image as ImageIcon, Paperclip, Send } from 'lucide-react';
import React, { useEffect } from 'react';

interface ConversationModalProps {
  isOpen: boolean;
  onClose: () => void;
  conversation: ChatMessage[];
}

const ConversationModal = ({ isOpen, onClose, conversation }: ConversationModalProps) => {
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

  const handleCopyText = (text: string) => {
    navigator.clipboard.writeText(text);
  };
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm"
      aria-labelledby="modal-title"
      role="dialog"
      aria-modal="true"
    >
      <div className="inline-block w-full max-w-4xl overflow-hidden text-left border border-border align-middle transition-all transform bg-background-secondary text-primary shadow-xl rounded-2xl">
        <div className="bg-background-color p-4 flex items-center justify-between border-b border-border">
          <div className="flex items-center">
            <img src={logo.src} alt="Bot" className="w-8 h-8 mr-2" />
            <h3 className="text-xl font-semibold leading-6 text-primary" id="modal-title">
              Conversation History
            </h3>
          </div>
          <button
            onClick={onClose}
            className="text-secondary hover:text-primary focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
          >
            <span className="sr-only">Close</span>
            <X className="w-6 h-6" aria-hidden="true" />
          </button>
        </div>

        <div className="p-6">
          <div className="bg-background-color rounded-lg p-4 h-[60vh] overflow-y-auto border border-border">
            {conversation.map((msg, index) => (
              <div
                key={index}
                className={`mb-4 flex ${msg.role === 'user' ? 'justify-start' : 'justify-end'}`}
              >
                <div
                  className={`max-w-[70%] ${
                    msg.role === 'user'
                      ? 'bg-primary/10 text-primary'
                      : 'bg-background-secondary text-primary border border-border/60'
                  } rounded-lg px-4 py-2 shadow-sm`}
                >
                  <div className="flex items-center mb-2">
                    {msg.role === 'user' ? (
                      <User className="w-5 h-5 mr-2" />
                    ) : (
                      <img src={logo.src} alt="Bot" className="w-5 h-5 mr-2" />
                    )}
                    <span className="font-semibold select-text">
                      {msg.role === 'user'
                        ? 'User'
                        : msg.role.charAt(0).toUpperCase() + msg.role.slice(1)}
                    </span>
                  </div>
                  {Array.isArray(msg.content) ? (
                    msg.content.map((item, idx) => (
                      <div key={idx} className="mb-2">
                        {item.type === 'image_url' && (
                          <div className="relative">
                            <img
                              src={item.image_url.url}
                              alt="attachment"
                              className="max-w-full h-auto rounded-lg shadow-sm"
                            />
                            <div className="absolute top-2 left-2 bg-black bg-opacity-50 text-white rounded-full p-1">
                              <ImageIcon className="w-4 h-4" />
                            </div>
                          </div>
                        )}
                      </div>
                    ))
                  ) : (
                    <p className="text-sm select-text">{msg.content}</p>
                  )}
                  <div className="text-xs opacity-70 mt-1 flex items-center select-text">
                    <span>{msg.time}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

export default ConversationModal;
