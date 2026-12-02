import Placeholder from "@/components/Placeholder";

export default async function EntityPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <Placeholder title={`Entity ${id}`} task="Task 12 Entity View" pic="Belva" />;
}
