import { useParams } from "react-router-dom";
import { EntityProfile } from "@/components/stats/EntityProfile";

export default function TeamPage() {
  const { teamId } = useParams();
  return <EntityProfile kind="teams" identifier={teamId} />;
}
