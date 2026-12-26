# Skill vocabulary

How Sprungjob names skills, so that a skill in a Job text, a skill in a CV and a learning offer are the same concept (#184, #73, #74). Built in stages: controlled vocabulary → metadata schema → taxonomy → thesaurus → ontology rules → knowledge graph. Each stage has to be usable on its own.

## Rule

A **Skill** is always an id, never free text:

- an ESCO skill URI (`http://data.europa.eu/esco/skill/…`, ESCO v1.2.x, German labels), or
- an own `sj:` id from `seeds/skills/sj_skill_concepts.csv`, when ESCO has no concept.

The LLM that reads Job texts maps phrases onto these ids. A phrase with no fitting id goes to the review list `seeds/skills/sj_skill_review_list.csv` (status `offen`). From there it becomes:

- a synonym of an ESCO skill → `seeds/skills/sj_esco_synonyms.csv` (ESCO has the concept, not the word, e.g. Flexibilität → "sich an Veränderungen anpassen"),
- a synonym of an `sj:` concept → its `alt_labels_de`,
- a new `sj:` concept → `seeds/skills/sj_skill_concepts.csv` (ESCO has no general concept, e.g. technisches Verständnis).

Never edit ESCO's own rows: a new ESCO version replaces them.

## What is here (v0)

| File | Stage | Content |
|---|---|---|
| `seeds/skills/sj_skill_concepts.csv` | 1 controlled vocabulary | 32 own concepts: driving-licence classes, certificates (Modul 95, Fahrerkarte, Staplerschein, EuP, EFKffT, MVAS, LSA, Schweißerpass, TRGS 519, Führerschein D, IfSG-Belehrung, § 34a GewO Unterrichtung and Sachkunde, Rettungsschwimmabzeichen), trade terms ESCO lacks, and two soft skills ESCO has no general concept for (technisches Verständnis, handwerkliches Geschick). `broader_esco_uri` links each to the nearest ESCO skill where there is one. |
| `seeds/skills/sj_skill_implications.csv` | 5 ontology rules | holding X satisfies a requirement for Y (CE ⇒ C, CE ⇒ BE, C ⇒ C1, C1 ⇒ B, BE ⇒ B, D ⇒ B, EFKffT ⇒ EuP, § 34a Sachkunde ⇒ Unterrichtung). Direct edges only. |
| `seeds/skills/sj_esco_synonyms.csv` | 1 + 4 thesaurus | Our German synonyms for ESCO skills (Flexibilität, Kundenberatung, Qualitätsbewusstsein and variants). `skill_labels` adds them as `alt` labels of the ESCO concept (`label_source = sj`), unless ESCO has the label already. A synonym whose URI is not in the pinned version warns and is skipped. |
| `models/marts/skill_directory.sql` | 1–3 | **The skill directory:** one row per Skill: the ESCO skills of the pinned version (`var esco_version`, latest complete run, `int_esco__pinned_run`) plus the `sj:` seeds. `skill_kind`: ESCO transversal skills → `ueberfachlich`, other ESCO skills → `fachlich`. |
| `models/marts/skill_labels.sql` | 1 + 4 | Every German label of every Skill, one row per (concept, label): ESCO preferred/alt/hidden labels (raw table `esco_raw.labels`) our synonyms for ESCO skills and the `sj:` preferred/alt labels; `label_source` = `esco` or `sj`. The lookup Job and CV phrases are matched against. |
| `seeds/skills/sj_skill_review_list.csv` | 1 review list | Phrases with no fitting Skill id and the decision for each: `offen`, `esco_synonym`, `sj_alt`, `sj_concept`, `verworfen`. Test `review_list_decisions_are_applied` fails when a phrase is marked decided but is not yet a label of its Skill. Seeded with the misses and umbrella terms of S1–S20 (26 open). |
| `models/marts/skill_web_export.sql` | export | One row per Skill for the web app: preferred label, kind, other labels and implied Skills pipe-joined. Written daily by job `web-export` (jobsuche.yml) to `gs://sprungjob-web/skills-web.json.gz`, ~3.5 MB JSON before gzip. |

The ESCO skills themselves (v1.2.1: 13,939 skills, 768 hierarchy concepts, German labels, synonyms and hidden labels) are crawled from the ESCO REST API by `data/esco` into `gs://sprungjob-prod/esco_raw/` (contract `contracts/esco_raw.odcs.yaml`, workflow `esco`, manual per ESCO release). Re-use is free with attribution under the European Commission reuse notice (Decision 2011/833/EU): "This service uses the ESCO classification of the European Commission." dbt reads them as sources `esco_raw.*` (BigQuery external tables `sprungjob_raw.esco_*`).

Why these concepts: 100 random career-changer Jobs (10 samples × 10, 637 skill mentions) were matched against ESCO's search. Results: 66 % direct hit (range 57–75 % over the samples), 21 % only near, 12 % no hit. 35 of the 79 misses were driving licences and driver certificates.

## Metadata schema for an extracted skill (stage 2)

One row per Job version × skill, in the table `job_skills`, filled offline by the pipeline. The table does not exist yet. Columns:

| Column | Type | Meaning |
|---|---|---|
| `job_id` | string | the Job (`referenznummer`) |
| `payload_hash` | string | the Job version the text came from; re-extract only when it changes |
| `concept_id` | string | ESCO URI or `sj:` id |
| `match_type` | string | `exact`, `broader` (the Job's phrase is more specific than the concept), `narrower`, `related`. Same meaning as SKOS mapping properties. |
| `requirement` | string | `pflicht` or `wunsch` ("idealerweise", "von Vorteil", "wünschenswert") |
| `skill_kind` | string | `fachlich`, `ueberfachlich`, `nachweis` |
| `source_phrase` | string | the phrase as written in the Job text |
| `provenance` | string | `facet`, `lexical`, `llm`, `ft-qwen3` |
| `model_version` | string | extractor model and prompt version |
| `confidence` | float | 0–1, calibrated before any threshold is set |
| `extracted_at` | timestamp | |

Working conditions are Job attributes, not skills. They go into Job fields, not into `job_skills`: shift work, weekend work, willingness to travel, Minijob, part time.

## Where we are (2026-12-26)

Measured on career-changer Jobs, LLM extraction + lexical match against ESCO + `sj:` (details and tables in #184):

| Test | Mentions | Hit | Only near | No hit |
|---|---|---|---|---|
| S1–S10, ESCO search only | 637 | 66 % | 21 % | 12 % |
| S1–S10, local index + `sj:` (circular: `sj:` built from these misses) | 620 | 81 % | 18 % | 1.3 % |
| S11–S20, new Jobs, unchanged `sj:` | 864 | 73 % | 25 % | 2.7 % |

After that test: 5 proofs added (D, IfSG, § 34a ×2, Rettungsschwimmer) and the five umbrella terms resolved
(3 ESCO synonyms, 2 new `sj:` concepts), which together were about 2/3 of "only near". Not re-measured yet.

Prod (BigQuery `sprungjob`): `skill_directory` 13,971 Skills (13,939 ESCO + 32 `sj:`), `skill_labels` 22,987 labels (22,841 from ESCO, 146 ours). ESCO v1.2.1 has no
German hidden labels. To move to a new ESCO version: run workflow `esco` with it, then raise `esco_version` in
`dbt_project.yml`; check the `sj_esco_synonyms` relationship warning afterwards.

Review list and web export are in place (#184). Next (#73): the hand-labelled benchmark of 200–500 Jobs
(owner), then extraction at scale into `job_skills` (schema above); its misses go to the review list.
