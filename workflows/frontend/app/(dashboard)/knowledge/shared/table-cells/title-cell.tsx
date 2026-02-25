interface TitleCellProps {
  title: string;
}

export const TitleCell = ({ title }: TitleCellProps) => {
  return (
    <div className="flex items-center h-12 ml-2 max-w-full pr-4">
      <p className="truncate text-sm">{title}</p>
    </div>
  );
};
