import React, { useRef, useState, useEffect, useMemo } from 'react';
import { Search } from 'lucide-react';
import { Icon } from '@/components/typography/brand';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { useRouter } from 'next/navigation';
import { APP_ROUTES } from '@/app/routes';
import { goToBlockById } from '@/lib/blocknote/goToBlockById';
import { Agent } from '@/app/(dashboard)/agents/types';
import { useAtomValue } from 'jotai';
import { activeFileAtom, isDevModeAtom } from '@/jotai/agents';
import { useIsMac } from '@/hooks/use-platform';
import { useKeyboardShortcut } from '@/lib/keyboard/shortcuts';

export interface SearchResult {
  text: string;
  fileNameWithType: string;
  fileName: string; // File name will sometimes prefix with "policies_", supporting_docs_, etc... so this just includes the raw file name
  blockId: string;
  folderPath: string;
}

interface SearchBarProps {
  selectedAgent: Agent;
  onSearchResultClick?: (result: SearchResult) => void;
}

const fileListSearchOrderComparitor =
  (currentFileName: string) => (lcQuery: string) => (a: SearchResult, b: SearchResult) => {
    const aIsCurrentFile = a.fileName === currentFileName;
    const bIsCurrentFile = b.fileName === currentFileName;

    if (aIsCurrentFile && !bIsCurrentFile) return -1;
    if (!aIsCurrentFile && bIsCurrentFile) return 1; // Current file should always come first

    const aExact = a.text.toLowerCase() === lcQuery;
    const bExact = b.text.toLowerCase() === lcQuery;
    if (aExact && !bExact) return -1;
    if (!aExact && bExact) return 1;
    return 0;
  };

interface SearchablePolicy {
  rawName: string;
  name: string;
  content: any[];
}

const SearchBar = ({ selectedAgent, onSearchResultClick }: SearchBarProps) => {
  const router = useRouter();
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);
  const searchInputRef = useRef<HTMLInputElement>(null);
  const [blockId, setBlockId] = useState('');
  const [isFocused, setIsFocused] = useState(false);
  const activeFile = useAtomValue(activeFileAtom);
  const isDevMode = useAtomValue(isDevModeAtom);
  const isMac = useIsMac();
  const shortcutText = useKeyboardShortcut('p');

  // Memoize searchable policies
  const searchablePolicies: SearchablePolicy[] = useMemo(() => {
    return selectedAgent?.policies
      ? [
          {
            rawName: 'brand',
            name: 'brand',
            content: selectedAgent.policies.brand?.blocks,
          },
          {
            rawName: 'rules',
            name: 'rules',
            content: selectedAgent.policies.rules?.blocks,
          },
          ...(selectedAgent.policies.supporting_docs?.map((policy: any) => ({
            name: `supporting_docs_${policy.name}`,
            rawName: policy.name,
            content: policy.blocks,
          })) || []),
          ...(selectedAgent.policies.scenarios?.map((policy: any) => ({
            name: `scenarios_${policy.name}`,
            rawName: policy.name,
            content: policy.blocks,
          })) || []),
          ...(selectedAgent.shared_policy_attachments?.map((att: any) => ({
            name: `scenarios_${att.template_name || att.resolved_version?.name}`,
            rawName: att.template_name || att.resolved_version?.name,
            content: att.resolved_version?.blocks,
          })) || []),
          // Add overrides and general policy files in dev mode
          ...(isDevMode
            ? [
                {
                  rawName: 'overrides',
                  name: 'overrides',
                  content: selectedAgent.policies.overrides?.blocks,
                },
              ]
            : []),
        ]
      : [];
  }, [selectedAgent?.policies, selectedAgent?.shared_policy_attachments, isDevMode]);

  // Helper function to recursively search content items
  const searchContentItems = React.useCallback(
    (
      contentItems: any[],
      lcQuery: string,
      results: SearchResult[],
      searchablePolicy: SearchablePolicy,
      blockId: string,
      seenResults: Set<string>,
    ) => {
      contentItems.forEach((item) => {
        // Handle text type
        if (item.type === 'text' && item.text) {
          const lcText = item.text.toLowerCase();
          if (lcText.includes(lcQuery)) {
            const resultKey = `${item.text}-${blockId}`;
            if (!seenResults.has(resultKey)) {
              seenResults.add(resultKey);
              results.push({
                text: item.text,
                fileNameWithType: searchablePolicy.name,
                fileName: searchablePolicy.rawName,
                blockId: blockId,
                folderPath: 'policies',
              });
            }
          }
        }
        // Handle action type
        else if (item.type === 'action' && item.props?.actionName) {
          const lcActionName = item.props.actionName.toLowerCase();
          if (lcActionName.includes(lcQuery)) {
            const resultKey = `API / Codeblock: ${item.props.actionName}-${blockId}`;
            if (!seenResults.has(resultKey)) {
              seenResults.add(resultKey);
              results.push({
                text: `API / Codeblock: ${item.props.actionName}`,
                fileNameWithType: searchablePolicy.name,
                fileName: searchablePolicy.rawName,
                blockId: blockId,
                folderPath: 'policies',
              });
            }
          }
        }
        // Handle mention type
        else if (item.type === 'mention' && item.props?.mention) {
          const lcMention = item.props.mention.toLowerCase();
          if (lcMention.includes(lcQuery)) {
            const resultKey = `Variable: ${item.props.mention}-${blockId}`;
            if (!seenResults.has(resultKey)) {
              seenResults.add(resultKey);
              results.push({
                text: `Variable: ${item.props.mention}`,
                fileNameWithType: searchablePolicy.name,
                fileName: searchablePolicy.rawName,
                blockId: blockId,
                folderPath: 'policies',
              });
            }
          }
        }

        // Recursively search both content and children arrays
        if (item.content && Array.isArray(item.content)) {
          searchContentItems(
            item.content,
            lcQuery,
            results,
            searchablePolicy,
            blockId,
            seenResults,
          );
        }
        if (item.children && Array.isArray(item.children)) {
          searchContentItems(
            item.children,
            lcQuery,
            results,
            searchablePolicy,
            blockId,
            seenResults,
          );
        }
      });
    },
    [],
  );

  const comparitor = useMemo(
    () => fileListSearchOrderComparitor(activeFile?.file),
    [activeFile?.file],
  );

  // Add search functionality
  const performSearch = React.useCallback(
    (query: string) => {
      if (!query.trim()) {
        setSearchResults([]);
        return;
      }

      const results: SearchResult[] = [];
      const seenResults = new Set<string>();
      const lcQuery = query.toLowerCase();

      searchablePolicies.forEach((policy) => {
        if (!policy.content) return;

        policy.content.forEach((block: any) => {
          if (!block.content) return;

          // Search through block content
          if (Array.isArray(block.content)) {
            searchContentItems(block.content, lcQuery, results, policy, block.id, seenResults);
          } else {
            // Handle string content
            const blockText = block.content;
            if (typeof blockText === 'string') {
              const lcBlockText = blockText.toLowerCase();
              if (lcBlockText.includes(lcQuery)) {
                const resultKey = `${blockText}-${block.id}`;
                if (!seenResults.has(resultKey)) {
                  seenResults.add(resultKey);
                  results.push({
                    text: blockText,
                    fileNameWithType: policy.name,
                    fileName: policy.rawName,
                    blockId: block.id,
                    folderPath: 'policies',
                  });
                }
              }
            }
          }

          // Search through block children
          if (block.children && Array.isArray(block.children)) {
            searchContentItems(block.children, lcQuery, results, policy, block.id, seenResults);
          }
        });
      });

      const sortedResults = results.sort(comparitor(lcQuery));

      setSearchResults(sortedResults.slice(0, 50)); // Limit to 50 results
    },
    [searchablePolicies, comparitor, searchContentItems],
  );

  // Add keyboard shortcut handler
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      const isInPoliciesSection = activeFile?.folder?.includes('policies');
      const isCorrectModifier = isMac ? e.metaKey : e.ctrlKey;
      if (isCorrectModifier && e.key === 'p' && isInPoliciesSection) {
        e.preventDefault();
        if (searchInputRef.current) {
          searchInputRef.current.focus();
        }
      }
    };

    document.addEventListener('keydown', handleKeyDown, true);
    return () => document.removeEventListener('keydown', handleKeyDown, true);
  }, [activeFile?.folder, isMac]);

  // Update search when query changes
  useEffect(() => {
    performSearch(searchQuery);
  }, [searchQuery, selectedAgent?.policies, performSearch]);

  // Handle search result click
  const handleSearchResultClick = (result: SearchResult) => {
    if (onSearchResultClick) {
      onSearchResultClick(result);
    } else {
      // Navigate to the file
      if (selectedAgent) {
        const section =
          result.fileNameWithType.startsWith('scenarios_') ||
          result.fileNameWithType.startsWith('supporting_docs_')
            ? `policies/${result.fileNameWithType}`
            : `policies_${result.fileNameWithType}`;

        router.push(APP_ROUTES.AGENTS.DETAIL.TAB(section, selectedAgent.id));

        setTimeout(() => {
          setBlockId(result.blockId);
        }, 300);
      }
    }
    // Close search
    setSearchQuery('');
  };

  useEffect(() => {
    if (blockId !== '') {
      goToBlockById(blockId);
      setBlockId('');
    }
  }, [blockId]);

  return (
    <div className="relative flex items-center w-full bg-background">
      <div className="absolute left-2 transition-colors duration-200">
        <Icon
          icon={
            <Search
              size={12}
              className={`transition-colors duration-200 ${isFocused ? 'text-primary' : 'text-secondary'}`}
            />
          }
        />
      </div>
      <input
        ref={searchInputRef}
        type="text"
        value={searchQuery}
        onChange={(e) => setSearchQuery(e.target.value)}
        onFocus={() => setIsFocused(true)}
        onBlur={() => setIsFocused(false)}
        placeholder={`Search policies... (${shortcutText})`}
        className="w-full h-8 pl-7 pr-2 text-xs bg-background/100 text-placeholder focus:text-primary focus:outline-none rounded-md transition-colors duration-200 focus:bg-hover"
      />
      {searchQuery && searchResults.length > 0 && (
        <div className="absolute top-full left-0 right-0 mt-1 bg-background border border-border rounded-md shadow-lg z-50 max-h-[250px] overflow-y-auto">
          {searchResults.map((result, index) => (
            <div
              key={index}
              className="px-3 py-2 cursor-pointer transition-colors duration-150 hover:bg-background-secondary"
              onClick={() => handleSearchResultClick(result)}
            >
              <div className="text-xs text-primary truncate">{result.text}</div>
              <div className="text-[11px] text-secondary truncate">
                {stringToSentenceCase(
                  result.fileNameWithType
                    .replace(/^supporting_docs_/, 'supporting_docs/')
                    .replace(/^scenarios_/, 'scenarios/'),
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default SearchBar;
