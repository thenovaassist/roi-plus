interface IcsEvent {
  title: string;
  date: string; // YYYY-MM-DD
  description?: string;
  location?: string;
  reminders?: { daysBefore: number }[];
}

export function generateIcs(event: IcsEvent): string {
  const dateFormatted = event.date.replace(/-/g, "");

  const alarms = (event.reminders ?? [{ daysBefore: 3 }, { daysBefore: 1 }, { daysBefore: 0 }])
    .map((r) => {
      const trigger = r.daysBefore === 0 ? "PT0S" : `-P${r.daysBefore}D`;
      return [
        "BEGIN:VALARM",
        `TRIGGER:${trigger}`,
        "ACTION:DISPLAY",
        `DESCRIPTION:${event.title} reminder`,
        "END:VALARM",
      ].join("\r\n");
    })
    .join("\r\n");

  const lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//ROI+//Deal Milestones//EN",
    "CALSCALE:GREGORIAN",
    "METHOD:PUBLISH",
    "BEGIN:VEVENT",
    `DTSTART;VALUE=DATE:${dateFormatted}`,
    `DTEND;VALUE=DATE:${dateFormatted}`,
    `SUMMARY:${escapeIcs(event.title)}`,
    event.description ? `DESCRIPTION:${escapeIcs(event.description)}` : "",
    event.location ? `LOCATION:${escapeIcs(event.location)}` : "",
    `UID:${crypto.randomUUID()}@roi-plus`,
    `DTSTAMP:${new Date().toISOString().replace(/[-:]/g, "").split(".")[0]}Z`,
    alarms,
    "END:VEVENT",
    "END:VCALENDAR",
  ]
    .filter(Boolean)
    .join("\r\n");

  return lines;
}

function escapeIcs(text: string): string {
  return text.replace(/[\\;,\n]/g, (match) => {
    if (match === "\n") return "\\n";
    return `\\${match}`;
  });
}
