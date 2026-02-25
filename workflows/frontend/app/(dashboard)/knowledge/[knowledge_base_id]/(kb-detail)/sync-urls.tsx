'use client';

import { useState, useEffect } from 'react';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { BodySmall } from '@/components/typography/brand';
import {
  useUrlConfigs,
  useCreateUrlConfigs,
  useUpdateUrlConfig,
  useDeleteUrlConfig,
} from '../../page.state';
import { toast } from 'sonner';
import { UrlConfig, ScrapeFrequency } from '../../types';
import { Plus, Trash2, Info } from 'lucide-react';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { Card } from '@/components/ui/card';

interface SyncUrlsModalProps {
  kbId: string;
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
}

export const SyncUrlsModal = ({ kbId, isOpen, onOpenChange }: SyncUrlsModalProps) => {
  const { data: existingConfigs } = useUrlConfigs(kbId);
  const createUrlConfigs = useCreateUrlConfigs();
  const updateUrlConfig = useUpdateUrlConfig();
  const deleteUrlConfig = useDeleteUrlConfig();

  const [urls, setUrls] = useState<UrlConfig[]>([
    {
      url: '',
      frequency: 'monthly',
      crawl_options: {
        sitemap_only: false,
        max_urls: 100,
        depth_limit: 1,
      },
    },
  ]);

  // Load existing configs when modal opens
  useEffect(() => {
    if (isOpen && existingConfigs && existingConfigs.length > 0) {
      setUrls(existingConfigs);
    } else if (isOpen) {
      // Reset to default if no configs
      setUrls([
        {
          url: '',
          frequency: 'monthly',
          crawl_options: {
            sitemap_only: false,
            max_urls: 10,
            depth_limit: 1,
          },
        },
      ]);
    }
  }, [isOpen, existingConfigs]);

  const handleAddUrl = () => {
    setUrls([
      ...urls,
      {
        url: '',
        frequency: 'monthly',
        crawl_options: {
          sitemap_only: false,
          max_urls: 100,
          depth_limit: 1,
        },
      },
    ]);
  };

  const handleRemoveUrl = async (index: number) => {
    const urlToRemove = urls[index];

    // If URL has an ID, delete it from backend
    if (urlToRemove.id) {
      try {
        await deleteUrlConfig.mutateAsync({
          urlConfigId: urlToRemove.id,
          kbId,
        });
        toast.success('URL removed successfully');
      } catch (error) {
        toast.error('Failed to remove URL');
        return;
      }
    }

    // Remove from local state
    if (urls.length === 1) {
      // If last URL, reset to empty
      setUrls([
        {
          url: '',
          frequency: 'monthly',
          crawl_options: {
            sitemap_only: false,
            max_urls: 100,
            depth_limit: 1,
          },
        },
      ]);
    } else {
      setUrls(urls.filter((_, i) => i !== index));
    }
  };

  const updateLocalUrlConfig = (index: number, updates: Partial<UrlConfig>) => {
    const newUrls = [...urls];
    newUrls[index] = { ...newUrls[index], ...updates };
    setUrls(newUrls);
  };

  const updateLocalCrawlOptions = (index: number, updates: Partial<UrlConfig['crawl_options']>) => {
    const newUrls = [...urls];
    newUrls[index].crawl_options = { ...newUrls[index].crawl_options, ...updates };
    setUrls(newUrls);
  };

  const validateUrls = () => {
    for (const urlConfig of urls) {
      if (!urlConfig.url.trim()) {
        return 'Please enter all URLs';
      }
      try {
        new URL(urlConfig.url);
      } catch {
        return `Invalid URL: ${urlConfig.url}`;
      }
    }
    return null;
  };

  const handleSave = async () => {
    const error = validateUrls();
    if (error) {
      toast.error(error);
      return;
    }

    try {
      // Separate new vs existing URLs
      const newUrls = urls.filter((u) => !u.id && u.url.trim());
      const existingUrls = urls.filter((u) => u.id);

      // Create new URL configs
      if (newUrls.length > 0) {
        await createUrlConfigs.mutateAsync({
          knowledge_base_id: kbId,
          urls: newUrls.map((urlConfig) => ({
            url: urlConfig.url,
            frequency: urlConfig.frequency,
            crawl_options: {
              ...urlConfig.crawl_options,
              max_urls: Math.min(Math.max(urlConfig.crawl_options.max_urls, 10), 5000),
              path_filters: urlConfig.crawl_options.path_filters?.filter((f) => f.length > 0),
              exclude_patterns: urlConfig.crawl_options.exclude_patterns?.filter(
                (f) => f.length > 0,
              ),
            },
          })),
        });
      }

      // Update existing URL configs
      for (const urlConfig of existingUrls) {
        if (urlConfig.id) {
          await updateUrlConfig.mutateAsync({
            urlConfigId: urlConfig.id,
            kbId,
            config: {
              url: urlConfig.url,
              frequency: urlConfig.frequency,
              crawl_options: {
                ...urlConfig.crawl_options,
                max_urls: Math.min(Math.max(urlConfig.crawl_options.max_urls, 10), 5000),
                path_filters: urlConfig.crawl_options.path_filters?.filter((f) => f.length > 0),
                exclude_patterns: urlConfig.crawl_options.exclude_patterns?.filter(
                  (f) => f.length > 0,
                ),
              },
            },
          });
        }
      }

      toast.success('URL configurations saved successfully');
      onOpenChange(false);
    } catch (error) {
      toast.error('Failed to save URL configurations');
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[700px] max-h-[90vh] flex flex-col">
        <DialogHeader>
          <DialogTitle>Configure URL Sync</DialogTitle>
          <BodySmall isSecondary className="mt-1">
            Configure URLs to scrape weekly or monthly. Weekly URLs are scraped every Sunday at 6am
            UTC. Monthly URLs are scraped on the 15th at 8am UTC.
          </BodySmall>
        </DialogHeader>

        <div className="flex-1 overflow-y-auto pr-2 space-y-6">
          {/* URL Configurations */}
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <Label>URLs to scrape</Label>
              <Button variant="outline" size="sm" onClick={handleAddUrl}>
                <Plus className="h-4 w-4 mr-2" />
                Add URL
              </Button>
            </div>

            <div className="space-y-4">
              {urls.map((urlConfig, index) => (
                <Card key={index} className="p-4 space-y-5 relative">
                  {/* Remove button */}
                  {urls.length > 1 && (
                    <Button
                      variant="ghost"
                      size="sm"
                      className="absolute top-2 right-2 h-8 w-8 p-0"
                      onClick={() => handleRemoveUrl(index)}
                    >
                      <Trash2 className="h-4 w-4 text-muted-foreground hover:text-destructive" />
                    </Button>
                  )}

                  {/* URL Input */}
                  <div>
                    <Label>URL</Label>
                    <Input
                      placeholder="https://example.com"
                      value={urlConfig.url}
                      onChange={(e) =>
                        updateLocalUrlConfig(index, {
                          url: e.target.value,
                        })
                      }
                      className="mt-1"
                    />
                  </div>

                  {/* Frequency Selector */}
                  <div>
                    <TooltipProvider>
                      <div className="flex items-center gap-2 mb-2">
                        <Label>Scrape Frequency</Label>
                        <Tooltip>
                          <TooltipTrigger asChild>
                            <Info className="h-4 w-4 text-muted-foreground cursor-help" />
                          </TooltipTrigger>
                          <TooltipContent>
                            <p>
                              How often to automatically scrape this URL. Weekly = every Sunday at
                              6am UTC. Monthly = 15th of each month at 8am UTC.
                            </p>
                          </TooltipContent>
                        </Tooltip>
                      </div>
                    </TooltipProvider>
                    <Select
                      value={urlConfig.frequency}
                      onValueChange={(value: ScrapeFrequency) =>
                        updateLocalUrlConfig(index, {
                          frequency: value,
                        })
                      }
                    >
                      <SelectTrigger className="w-full bg-background-secondary">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="weekly">Weekly (Sundays 6am UTC)</SelectItem>
                        <SelectItem value="monthly">Monthly (15th 8am UTC)</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>

                  {/* Crawl Options Grid */}
                  <div className="grid grid-cols-3 gap-4">
                    <div>
                      <TooltipProvider>
                        <div className="flex items-center gap-2 mb-2">
                          <Label className="text-sm">Crawl Depth</Label>
                          <Tooltip>
                            <TooltipTrigger asChild>
                              <Info className="h-3 w-3 text-muted-foreground cursor-help" />
                            </TooltipTrigger>
                            <TooltipContent>
                              <p>
                                How many link levels deep to crawl. 1 = just the page, 2 = page +
                                one click away, 3 = two clicks deep
                              </p>
                            </TooltipContent>
                          </Tooltip>
                        </div>
                      </TooltipProvider>
                      <Select
                        value={urlConfig.crawl_options.depth_limit?.toString() || '1'}
                        onValueChange={(value) =>
                          updateLocalCrawlOptions(index, {
                            depth_limit: parseInt(value),
                          })
                        }
                      >
                        <SelectTrigger className="bg-background-secondary">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="1">1 (Shallow)</SelectItem>
                          <SelectItem value="2">2 (Medium)</SelectItem>
                          <SelectItem value="3">3 (Deep)</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>

                    <div>
                      <TooltipProvider>
                        <div className="flex items-center gap-2 mb-2">
                          <Label className="text-sm">Sitemap Only</Label>
                          <Tooltip>
                            <TooltipTrigger asChild>
                              <Info className="h-3 w-3 text-muted-foreground cursor-help" />
                            </TooltipTrigger>
                            <TooltipContent>
                              <p>
                                If Yes, only scrape URLs from sitemap.xml. If No, follow all links
                                up to the depth limit
                              </p>
                            </TooltipContent>
                          </Tooltip>
                        </div>
                      </TooltipProvider>
                      <Select
                        value={urlConfig.crawl_options.sitemap_only.toString()}
                        onValueChange={(value) =>
                          updateLocalCrawlOptions(index, {
                            sitemap_only: value === 'true',
                          })
                        }
                      >
                        <SelectTrigger className="bg-background-secondary">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="true">Yes</SelectItem>
                          <SelectItem value="false">No</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>

                    <div>
                      <TooltipProvider>
                        <div className="flex items-center gap-2 mb-2">
                          <Label className="text-sm">Max URLs</Label>
                          <Tooltip>
                            <TooltipTrigger asChild>
                              <Info className="h-3 w-3 text-muted-foreground cursor-help" />
                            </TooltipTrigger>
                            <TooltipContent>
                              <p>Maximum number of pages to scrape (10-5000)</p>
                            </TooltipContent>
                          </Tooltip>
                        </div>
                      </TooltipProvider>
                      <Input
                        type="number"
                        min={10}
                        max={5000}
                        value={urlConfig.crawl_options.max_urls}
                        onChange={(e) =>
                          updateLocalCrawlOptions(index, {
                            max_urls: parseInt(e.target.value) || 100,
                          })
                        }
                      />
                    </div>
                  </div>

                  {/* Optional Filters */}
                  <div className="space-y-3">
                    <div>
                      <Label className="text-sm text-muted-foreground">
                        Path filters (optional, comma separated)
                      </Label>
                      <Input
                        placeholder="E.g. /docs, /api"
                        value={urlConfig.crawl_options.path_filters?.join(', ') || ''}
                        onChange={(e) =>
                          updateLocalCrawlOptions(index, {
                            path_filters: e.target.value.split(',').map((f) => f.trim()),
                          })
                        }
                        className="mt-1"
                      />
                    </div>

                    <div>
                      <Label className="text-sm text-muted-foreground">
                        Exclude patterns (optional, comma separated)
                      </Label>
                      <Input
                        placeholder="E.g. *login*, *signup*"
                        value={urlConfig.crawl_options.exclude_patterns?.join(', ') || ''}
                        onChange={(e) =>
                          updateLocalCrawlOptions(index, {
                            exclude_patterns: e.target.value.split(',').map((f) => f.trim()),
                          })
                        }
                        className="mt-1"
                      />
                    </div>
                  </div>
                </Card>
              ))}
            </div>
          </div>
        </div>

        <DialogFooter className="border-t pt-4">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button onClick={handleSave}>Save Configuration</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
