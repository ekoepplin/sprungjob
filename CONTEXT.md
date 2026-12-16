# Sprungjob

A job board for career changers (Quereinsteiger) seeking work in Germany: they browse job postings, pick one, and generate a CV from a template.

## Language

**JobSeeker**:
An account holder using the platform to find work and generate a CV. Always a career changer in this domain — profession-agnostic, scoped via the Jobsuche API's `quereinstieg` filter rather than one target profession.
_Avoid_: User, Candidate, Applicant

**Job**:
A job posting fetched from Bundesagentur für Arbeit's Jobsuche service, via an interface BA has publicly stated is not intended for third-party automated use. Sprungjob does not create, own, or have a licensed right to this data. All Jobs are stored, not only career-changer ones; only the JobSeeker is scoped to career changers.
_Avoid_: Listing, Posting, Vacancy, Stelle

**Cell**:
One Jobsuche search (a set of filters) that matches at most 10,000 Jobs, so it can be paged completely. Cells split on single-valued facets are disjoint and sum exactly to their parent.
_Avoid_: Bucket, Partition, Chunk

**Catalog**:
The versioned set of Cells that together cover all Jobs. Planned once and re-split when a Cell grows past the cap.

**Slice**:
One of the Catalog's 7 parts. A daily run fetches the next Slice after the last complete run, at most one run per UTC day, so every Cell is fetched once every 7 daily runs (a week, plus a day per missed day).

**Delta**:
The Jobs published today or yesterday (`veroeffentlichtseit=1`), fetched every day in their own Cells. A Delta fetch is never evidence that a Job is gone.

**Sighting**:
One observation of a Job in one Cell fetch. The raw data is append-only Sightings; current Jobs and history are derived from them.
_Avoid_: Snapshot row, Record

**Removal**:
A Job that is no longer listed. Derived only from complete fetches of Catalog Cells: first missing from its last Cell, then confirmed once every Cell was fetched again without it.
_Avoid_: Deletion

**CVTemplate**:
A swappable visual design definition used to render a JobSeeker's CV data into a document. Ten exist, each modelled on a popular open-source CV template: Alta (default), Klassisch (ATS-friendly), Seitenleiste, Modern, Kompakt, Elegant, Spalten, Bänder, Zeitleiste and Kasten. The JobSeeker picks one in the CV editor; the choice is stored separately from their data.
_Avoid_: Theme, Layout, Design

**CV**:
The document generated from a JobSeeker's data via a CVTemplate.
_Avoid_: Resume, Lebenslauf (fine as UI-facing German label, but the domain term stays CV)

**Anschreiben**:
The cover letter a JobSeeker writes for one Job, produced with the help of their local agent
(#72). Its template lives with the CV templates in `cv-templates/`. Like the CV, it is never
sent to Sprungjob.
_Avoid_: Cover letter, Motivationsschreiben (both fine in UI-facing German)
