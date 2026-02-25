'use client';

import { KnowledgeBase } from '../types';
import { formatDate } from '../utils';
import { KnowledgeBaseCardContextMenu } from './knowledge-base-context-menu/context-menu';
import { Card, CardContent, CardFooter, CardHeader } from '@/components/ui/card';
import Link from 'next/link';
import { Heading5 } from '@/components/typography/brand/Heading';
import { BodySmall } from '@/components/typography/brand/Body';
import { File } from 'lucide-react';
import { Icon } from '@/components/typography/brand';

interface KnowledgeBaseCardProps {
  kb: KnowledgeBase;
}

export const KnowledgeBaseCard = ({ kb }: KnowledgeBaseCardProps) => {
  return (
    <Link href={`/knowledge/${kb.id}`}>
      <Card className="group w-full h-[220px] transition-all duration-200 hover:shadow-md hover:cursor-pointer hover:border-primary/20 hover:bg-hover relative overflow-hidden rounded-md flex">
        {/* Left side image area */}
        <div className="w-1/3 h-full relative">
          <div className="absolute inset-0 bg-gradient-to-br from-theme-purple-400/30 via-theme-purple-300/15 to-theme-purple-500/10 flex items-center justify-center">
            <div className="flex p-4 bg-white/10 backdrop-blur-sm w-full h-full justify-center items-center">
              <Icon size="xl" className="w-20 h-20 text-theme-purple-500/80" icon={<File />} />
            </div>
          </div>
        </div>

        {/* Right side content */}
        <div className="w-2/3 flex flex-col p-0 h-[220px]">
          <CardHeader className="pt-4 pb-1 flex flex-col justify-between">
            <div>
              <Heading5 className="line-clamp-1 group-hover:text-primary transition-colors pr-4">
                {kb.name}
              </Heading5>
              <div className="mt-2">
                {kb.description ? (
                  <BodySmall isSecondary={true} className="line-clamp-3">
                    {kb.description}
                  </BodySmall>
                ) : (
                  <BodySmall isSecondary={true} className="line-clamp-3 italic">
                    No description provided
                  </BodySmall>
                )}
              </div>
            </div>
            <div className="flex pt-2">
              <div className="rounded-full bg-background-primary flex items-center">
                <BodySmall className="font-medium">{kb.document_count}</BodySmall>
              </div>
              <BodySmall className="ml-1 text-secondary">documents</BodySmall>
            </div>
          </CardHeader>

          <CardFooter className="pt-2 pb-2 border-t border-border/50 mt-auto flex-col items-start">
            <div className="flex flex-col gap-1 w-full">
              <BodySmall className="text-secondary">
                <span>Created:</span>
                <span className="ml-1 font-medium"> {formatDate(kb.created_at)}</span>
              </BodySmall>
              <BodySmall className="text-secondary">
                <span>Updated:</span>
                <span className="ml-1 font-medium"> {formatDate(kb.updated_at)}</span>
              </BodySmall>
            </div>
          </CardFooter>
        </div>
        <div
          className="absolute top-2 right-2 opacity-70 hover:opacity-100 transition-opacity"
          onClick={(e) => {
            e.preventDefault();
            e.stopPropagation();
          }}
        >
          <KnowledgeBaseCardContextMenu kb={kb} />
        </div>
      </Card>
    </Link>
  );
};
