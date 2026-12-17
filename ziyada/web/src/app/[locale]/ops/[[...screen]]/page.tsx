"use client";

import { useParams } from "next/navigation";
import { OpsDesk } from "@/components/Desk";

export default function OpsPage() {
  const params = useParams<{ screen?: string[] }>();
  return <OpsDesk screen={params.screen?.[0] || ""} />;
}
