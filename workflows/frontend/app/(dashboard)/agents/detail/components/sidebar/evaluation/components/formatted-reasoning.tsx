export const FormattedReasoning = ({ text }: { text: string }) => {
  const withBreaks = text
    .replace(/(Failure Condition\s*\d+:)/gi, '\n$1')
    .replace(/(Condition\s*\d+:)/gi, '\n$1')
    .replace(/(Failure condition evaluation\s*\(.*?\)\s*:)/gi, '\n$1');

  const parts = withBreaks
    .split('\n')
    .map((p) => p.trim())
    .filter(Boolean);

  const head = parts[0];
  const rest = parts.slice(1);

  return (
    <>
      {head && <p className="text-sm text-foreground leading-relaxed">{head}</p>}
      {rest.length > 0 && (
        <ul className="mt-2 list-disc list-inside space-y-1 text-sm text-foreground">
          {rest.map((line, idx) => {
            const m = line.match(
              /^(Failure Condition\s*\d+:|Condition\s*\d+:|Failure condition evaluation\s*\(.*?\)\s*:)([\s\S]*)$/i,
            );
            if (m) {
              return (
                <li key={idx}>
                  <span className="font-medium">{m[1]}</span>
                  {m[2]}
                </li>
              );
            }
            return <li key={idx}>{line}</li>;
          })}
        </ul>
      )}
    </>
  );
};
