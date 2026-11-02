import { useParams } from "react-router-dom";
import { EntityProfile } from "@/components/stats/EntityProfile";

export default function PlayerPage() {
  const { playerId } = useParams();
  return <EntityProfile kind="players" identifier={playerId} />;
}
