import Link from "next/link";

import { BrandMark } from "./BrandMark";
import { ThemePicker } from "./theme/ThemePicker";

export function AppHeader({
  home = false,
  projector = false,
}: {
  home?: boolean;
  projector?: boolean;
}) {
  return (
    <header className="theme-header">
      {home ? (
        <span className="wordmark">
          <BrandMark />
        </span>
      ) : (
        <Link className="wordmark" href="/">
          <BrandMark />
        </Link>
      )}
      {!projector && <ThemePicker />}
    </header>
  );
}
