import { redirect } from "next/navigation";

/** Jobs now live inside their grades. */
export default async function StructureTitlesPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  redirect(`/${locale}/dashboard/structure/grades`);
}
