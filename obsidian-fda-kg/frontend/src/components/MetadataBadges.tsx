import type { Metadata } from "../types/api";
import { Badge } from "./ui/Badge";

type Props = {
  metadata: Metadata;
  approvalStatus?: string;
  accessLevel?: string;
};

function toneForApproval(value?: string) {
  if (value === "approved") return "green";
  if (value === "draft") return "yellow";
  if (value === "archived") return "red";
  return "neutral";
}

function toneForAccess(value?: string) {
  if (value === "public") return "green";
  if (value === "restricted") return "red";
  return "blue";
}

export function MetadataBadges({ metadata, approvalStatus, accessLevel }: Props) {
  const ownerUnit = metadata.owner_unit;
  const type = metadata.type;

  return (
    <div className="flex flex-wrap gap-2">
      {approvalStatus ? <Badge tone={toneForApproval(approvalStatus)}>{approvalStatus}</Badge> : null}
      {accessLevel ? <Badge tone={toneForAccess(accessLevel)}>{accessLevel}</Badge> : null}
      {ownerUnit ? <Badge>{`owner: ${ownerUnit}`}</Badge> : null}
      {type ? <Badge>{`type: ${type}`}</Badge> : null}
    </div>
  );
}
