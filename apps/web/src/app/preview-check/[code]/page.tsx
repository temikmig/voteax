import { notFound } from "next/navigation";

export const dynamic = "force-dynamic";
export const metadata = { robots: { index: false, follow: false } };

export default async function PreviewCheck({
  params,
}: {
  params: Promise<{ code: string }>;
}) {
  const { code } = await params;
  const environment = process.env.VERCEL_ENV;
  const enabled =
    process.env.VOTEAX_PREVIEW_PROBE === "1" &&
    (environment === undefined ||
      environment === "development" ||
      environment === "preview");

  if (!enabled || code !== "voteax") notFound();

  return <main>Проверка маршрута Preview</main>;
}
