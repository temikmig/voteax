import Image from "next/image";

import { APP_TITLE } from "./app-title";

export function BrandMark() {
  return (
    <>
      <Image
        src="/voteax-emblem.png"
        alt=""
        width={28}
        height={28}
        unoptimized
      />
      <span>{APP_TITLE}</span>
    </>
  );
}
