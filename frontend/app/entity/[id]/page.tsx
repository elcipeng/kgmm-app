import EntityView from "../EntityView";

export default async function EntityPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <EntityView id={id} />;
}
