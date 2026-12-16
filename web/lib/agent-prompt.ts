// Clipboard prompt for #72: the JobSeeker pastes it into their local agent (Pi, Claude Code),
// which reads their CV and Anschreiben templates and tailors them to one Job.
// Plain text, no account data: only what the Job listing shows.

export type AgentPromptJob = {
  refnr: string;
  title: string;
  company: string | null;
  location: string | null;
  publishedAt: string | null;
  externalUrl: string;
};

const JOB_DETAIL = "https://www.arbeitsagentur.de/jobsuche/jobdetail/";

export function jobUrl(job: AgentPromptJob): string {
  return job.externalUrl || JOB_DETAIL + job.refnr;
}

export function agentPrompt(job: AgentPromptJob): string {
  const where = [job.company, job.location].filter(Boolean).join(", ");
  return [
    "Schneide meine Bewerbungsunterlagen auf diese Stellenanzeige zu.",
    "",
    "Stelle:",
    `- Titel: ${job.title}`,
    where ? `- Arbeitgeber: ${where}` : null,
    job.publishedAt ? `- Erstveröffentlicht: ${job.publishedAt}` : null,
    `- Anzeige: ${jobUrl(job)}`,
    `- Referenznummer: ${job.refnr}`,
    "",
    "Vorgehen:",
    "1. Lies meine Vorlagen für Anschreiben und Lebenslauf (siehe cv-templates/ in diesem Repo).",
    "2. Lies die Stellenanzeige über den Link. Wenn er nicht aufrufbar ist, frage mich nach dem Text.",
    "3. Erstelle daraus:",
    "   - ein Anschreiben, das auf diese Stelle und diesen Arbeitgeber eingeht;",
    "   - einen Lebenslauf, dessen Stationen und Tätigkeiten zur Stelle passen.",
    "4. Erfinde keine Angaben. Frage mich, wenn dir etwas für die Stelle fehlt oder unklar ist.",
    "",
    "Schreibe neue Dateien, überschreibe meine Vorlagen nicht.",
  ]
    .filter((line): line is string => line !== null)
    .join("\n");
}