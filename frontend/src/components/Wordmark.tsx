interface WordmarkProps {
  large?: boolean;
}

/**
 * Text wordmark placeholder.
 * TODO(owner): replace with the official KMUTT / MOD-SA logo when the university logo files
 * and usage permission are available. Do not redraw or approximate the university seal.
 */
export default function Wordmark({ large = false }: WordmarkProps) {
  return <span className={large ? "wordmark wordmark-lg" : "wordmark"}>MOD-SA</span>;
}
