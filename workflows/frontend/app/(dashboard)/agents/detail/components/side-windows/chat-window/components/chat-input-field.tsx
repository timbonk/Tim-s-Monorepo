'use client';

import { uploadImage } from '@/app/(dashboard)/agents/actions';
import {
  ContentItem,
  ImageInput,
  MessageRole,
  OpenAIMessage,
  TextInput,
} from '@/app/(dashboard)/agents/types';
import { Button } from '@/components/ui/button';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { useAtomValue } from 'jotai';
import { ArrowUp, Image, X } from 'lucide-react';
import { useState, useRef } from 'react';

interface ChatInputProps {
  sendMessage: (message: OpenAIMessage) => void;
  isHideImageForm?: boolean;
}

interface ImagePreview {
  url: string;
  file?: File;
  isUploading?: boolean;
}

interface ImagePreviewOverlayProps {
  previews: ImagePreview[];
  onRemove: (index: number) => void;
}

const ImagePreviewOverlay = ({ previews, onRemove }: ImagePreviewOverlayProps) => {
  if (previews.length === 0) return null;

  return (
    <div className="mb-2 backdrop-blur-sm rounded-lg pt-3 px-3">
      <div className="flex flex-wrap gap-2">
        {previews.map((preview, index) => (
          <div key={index} className="relative">
            <div className="w-[50px] h-[50px] rounded-lg overflow-hidden bg-background-color border border-border/60">
              <img src={preview.url} alt="Preview" className="w-full h-full object-cover" />
              {preview.isUploading && (
                <div className="flex bg-black/50 items-center justify-center">
                  <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                </div>
              )}
            </div>

            <button
              onClick={() => onRemove(index)}
              className="absolute -top-1.5 -right-1.5 flex items-center justify-center w-5 h-5 rounded-full bg-background-secondary border border-border/60 text-secondary hover:bg-hover hover:text-primary transition-colors"
            >
              <X className="w-3 h-3" />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
};

export const ChatInputField = ({ sendMessage, isHideImageForm = false }: ChatInputProps) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [input, setInput] = useState('');
  const [isUploading, setIsUploading] = useState(false);
  const [imagePreviews, setImagePreviews] = useState<ImagePreview[]>([]);
  const fileInputRef = useRef<HTMLInputElement>(null);

  function handleChange(e: React.ChangeEvent<HTMLInputElement>) {
    setInput(e.target.value);
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === 'Enter') {
      handleSend();
    }
  }

  async function handleSend() {
    let content: ContentItem[] = [];

    const text_content: TextInput = {
      type: 'text',
      text: input.trim(),
    };

    const image_content: ImageInput[] = imagePreviews.map((preview) => ({
      type: 'image_url',
      image_url: { url: preview.url },
    }));

    if (imagePreviews.length > 0) {
      content = [...content, ...image_content];
    }

    if (input.trim()) {
      content = [...content, text_content];
    }

    const message: OpenAIMessage = {
      role: MessageRole.USER,
      content,
    };

    sendMessage(message);
    setInput('');
    setImagePreviews([]);
  }

  async function handleImageUpload(file: File): Promise<string | null> {
    if (!accessToken) return null;
    return uploadImage(accessToken, file);
  }

  async function handleFileSelect(e: React.ChangeEvent<HTMLInputElement>) {
    const files = e.target.files;
    if (!files?.length) return;

    setIsUploading(true);

    // Add temporary previews
    const newPreviews = Array.from(files).map((file) => ({
      url: URL.createObjectURL(file),
      file,
      isUploading: true,
    }));

    setImagePreviews((prev) => [...prev, ...newPreviews]);

    try {
      const uploadPromises = Array.from(files).map(async (file, index) => {
        const uploadedUrl = await handleImageUpload(file);
        if (uploadedUrl) {
          setImagePreviews((prev) =>
            prev.map((preview, i) => {
              if (preview.file === file) {
                URL.revokeObjectURL(preview.url);
                return { url: uploadedUrl, isUploading: false };
              }
              return preview;
            }),
          );
        }
        return uploadedUrl;
      });

      await Promise.all(uploadPromises);
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    }
  }

  function handleRemoveImage(index: number) {
    setImagePreviews((prev) => {
      const newPreviews = [...prev];
      const removed = newPreviews.splice(index, 1)[0];
      if (removed.file) {
        URL.revokeObjectURL(removed.url);
      }
      return newPreviews;
    });
  }

  return (
    <div className="flex flex-col rounded-2xl border border-border/60 bg-background-secondary/70">
      {/* Input Container */}
      <ImagePreviewOverlay previews={imagePreviews} onRemove={handleRemoveImage} />
      <div className="flex w-full justify-between items-center rounded-xl border border-border/60 px-3 py-2">
        <input
          value={input}
          onChange={handleChange}
          onKeyDown={handleKeyDown}
          placeholder="Type your message..."
          className="flex-1 border-0 text-primary text-sm focus:ring-0 focus:outline-none shadow-none focus:shadow-none bg-transparent placeholder:text-placeholder"
          autoComplete="off"
          data-form-type="other"
        />
        <div className="flex items-center gap-2">
          {!isHideImageForm && (
            <div className="flex items-center gap-2">
              <input
                type="file"
                ref={fileInputRef}
                className="hidden"
                accept="image/*"
                multiple
                onChange={handleFileSelect}
              />

              <Button
                variant="ghost"
                size="icon"
                onClick={() => fileInputRef.current?.click()}
                className="text-secondary hover:text-primary hover:bg-hover"
                disabled={isUploading}
              >
                <Image className="h-5 w-5" />
              </Button>
            </div>
          )}
          <button
            onClick={handleSend}
            className="disabled:bg-border bg-primary disabled:text-secondary text-input-secondary hover:bg-primary/90 rounded-lg p-2 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            disabled={!input.trim() && imagePreviews.length === 0}
          >
            <ArrowUp size={16} />
          </button>
        </div>
      </div>
    </div>
  );
};
