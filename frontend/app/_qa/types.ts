// tipe respons /api/qa (task 15 dan 16, pic abid)
export type Citation = {
  n: number;
  citedText: string;
  startBlock: number;
  endBlock: number;
};

export type Segment = { text: string; citations: Citation[] };

export type EvidenceCard = {
  n: number;
  id: string;
  source: string;
  kind: string;
  kindLabel: string;
  title: string;
  blocks: string[];
  score: number;
  via: string[];
  entities: string[];
  docId: string | null;
  page: number | null;
  assetId?: string;
  number?: string;
  caption?: string;
  imageUrl?: string;
  sourceUrl?: string;
  entityLink: string;
  cited?: boolean;
};

export type LinkedEntity = { id: string; label: string; type: string; matched: string; method: string };

export type GraphNode = { id: string; label: string; group: string };
export type GraphEdge = { source: string; target: string; label: string };

export type QaData = {
  question: string;
  mode: "llm" | "extractive";
  model: string | null;
  warning: string | null;
  answer: { text: string; segments: Segment[] };
  entities: LinkedEntity[];
  keywords: string[];
  citations: EvidenceCard[];
  subgraph: { nodes: GraphNode[]; edges: GraphEdge[] };
  queries: { name: string; query: string }[];
  timing: { retrievalMs: number; totalMs: number };
};

export type QaStatus = { llmEnabled: boolean; model: string | null; assets: number; entities: number };
export type Example = { cq: string; question: string };
