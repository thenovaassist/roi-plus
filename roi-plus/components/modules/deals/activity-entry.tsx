import { Sparkles, User, Settings } from "lucide-react";
import type { Database } from "@/types/database";

type Activity = Database["public"]["Tables"]["activities"]["Row"];

const typeLabels: Record<string, string> = {
  note: "Note",
  email: "Email",
  text: "Text",
  call: "Call",
  milestone_update: "Milestone",
  jarvis_alert: "Jarvis",
  document_upload: "Document",
  status_change: "Status",
};

interface ActivityEntryProps {
  activity: Activity;
}

export function ActivityEntry({ activity }: ActivityEntryProps) {
  const AuthorIcon =
    activity.author_type === "jarvis"
      ? Sparkles
      : activity.author_type === "system"
        ? Settings
        : User;

  const timeStr = new Date(activity.created_at).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });

  return (
    <div className="flex gap-3 py-2">
      <div className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-muted">
        <AuthorIcon className="h-3 w-3 text-muted-foreground" />
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <span className="rounded bg-muted px-1.5 py-0.5 text-[10px] text-muted-foreground">
            {typeLabels[activity.activity_type] ?? activity.activity_type}
          </span>
          <span className="text-[10px] text-muted-foreground">{timeStr}</span>
        </div>
        {activity.content && (
          <p className="mt-0.5 text-sm">{activity.content}</p>
        )}
      </div>
    </div>
  );
}
