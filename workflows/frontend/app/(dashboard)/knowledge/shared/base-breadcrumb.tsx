import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbSeparator,
} from '@/components/ui/breadcrumb';
import PageHeader from '@/components/typography/PageHeader';

export interface BaseBreadcrumbItem {
  title: string;
  href: string;
  onClick?: (e: React.MouseEvent) => void;
}

interface BaseBreadcrumbProps {
  items: BaseBreadcrumbItem[];
  title?: string;
  onTitleClick?: () => void;
}

export const BaseBreadcrumb = ({ items, title, onTitleClick }: BaseBreadcrumbProps) => {
  return (
    <div className="flex items-center gap-2">
      <Breadcrumb>
        <BreadcrumbList>
          {title && (
            <BreadcrumbItem>
              <div
                onClick={onTitleClick && items?.length > 0 ? onTitleClick : undefined}
                className={onTitleClick && items?.length > 0 ? 'cursor-pointer' : ''}
              >
                <PageHeader title={title} />
              </div>
            </BreadcrumbItem>
          )}
          {items?.length > 0 && title && <BreadcrumbSeparator />}
          {items.map((item, index) => (
            <BreadcrumbItem key={index}>
              <BreadcrumbLink
                href={item.href}
                onClick={item.onClick}
                className={`${index === items?.length - 1 ? 'text-primary cursor-default' : 'text-secondary hover:text-primary'}`}
              >
                {item.title.length > 25 ? `${item.title.slice(0, 25)}...` : item.title}
              </BreadcrumbLink>
              {index < items.length - 1 && <BreadcrumbSeparator />}
            </BreadcrumbItem>
          ))}
        </BreadcrumbList>
      </Breadcrumb>
    </div>
  );
};
