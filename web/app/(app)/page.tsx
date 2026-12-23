import { Overview } from "@/components/overview";
import { Empty, Title } from "@/components/ui";
import { getProfile } from "@/lib/profile";

export default async function OverviewPage() {
  const p = await getProfile();
  if (!p) return <><Title>Overview</Title><Empty /></>;
  return <Overview p={p} />;
}
