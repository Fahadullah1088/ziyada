"use client";

import { useParams } from "next/navigation";
import { LotRoom } from "@/components/LotRoom";

export default function LotPage() {
  const params = useParams<{ code: string }>();
  return <LotRoom code={params.code} />;
}
