import SearchView from "./SearchView";

export const metadata = { title: "Search, KGMM" };

export default async function SearchPage({
  searchParams,
}: {
  searchParams: Promise<{ q?: string; type?: string }>;
}) {
  const { q, type } = await searchParams;
  return <SearchView initialQ={q ?? ""} initialType={type ?? null} />;
}
