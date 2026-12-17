interface WordmarkProps {
  large?: boolean;
  withIcon?: boolean;
}

/**
 * TODO(owner): the mark in /brand/logo is traced from a concept design board,
 * not a confirmed master logo (see MODSA-Brand-Kit README). Replace with the
 * official KMUTT / MOD-SA logo once approved. Do not redraw or approximate the
 * university seal.
 */
export default function Wordmark({ large = false, withIcon = false }: WordmarkProps) {
  return (
    <span className={large ? "wordmark wordmark-lg" : "wordmark"}>
      {withIcon && (
        <img className="wordmark-icon" src="/brand/logo/logo-head-board.svg" alt="" width={28} height={28} />
      )}
      MOD-SA
    </span>
  );
}
