interface IconProps {
  name: string;
  size?: number;
  className?: string;
}

/** Renders a symbol from the brand icon sprite (/brand/icons/sprite.svg), themed via currentColor. */
export default function Icon({ name, size = 20, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" className={className}>
      <use href={`/brand/icons/sprite.svg#${name}`} />
    </svg>
  );
}
