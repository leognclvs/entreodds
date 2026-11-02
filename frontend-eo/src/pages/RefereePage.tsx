import { useParams } from "react-router-dom";
import { EntityProfile } from "@/components/stats/EntityProfile";

export default function RefereePage() {
  const { refereeName } = useParams();
  return <EntityProfile kind="referees" identifier={refereeName} />;
}
