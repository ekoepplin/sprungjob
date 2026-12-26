# Skill vocabulary

How Sprungjob names skills, so that a skill in a Job text, a skill in a CV and a learning offer are the same concept (#184, #73, #74). Built in stages: controlled vocabulary → metadata schema → taxonomy → thesaurus → ontology rules → knowledge graph. Each stage has to be usable on its own.

## Rule

A **Skill** is always an id, never free text:

- an ESCO skill URI (`http://data.europa.eu/esco/skill/…`, ESCO v1.2.x, German labels), or
- an own `sj:` id from `seeds/skills/sj_skill_concepts.csv`, when ESCO has no concept.

The LLM that reads Job texts maps phrases onto these ids. A phrase with no fitting id goes to a review list. From there it becomes a synonym (`alt_labels_de`) or a new `sj:` concept.

## What is here (v0)

| File | Stage | Content |
|---|---|---|
| `seeds/skills/sj_skill_concepts.csv` | 1 controlled vocabulary | 30 own concepts: driving-licence classes, certificates (Modul 95, Fahrerkarte, Staplerschein, EuP, EFKffT, MVAS, LSA, Schweißerpass, TRGS 519, Führerschein D, IfSG-Belehrung, § 34a GewO Unterrichtung and Sachkunde, Rettungsschwimmabzeichen), and trade terms ESCO lacks. `broader_esco_uri` links each to the nearest ESCO skill where there is one. |
| `seeds/skills/sj_skill_implications.csv` | 5 ontology rules | holding X satisfies a requirement for Y (CE ⇒ C, CE ⇒ BE, C ⇒ C1, C1 ⇒ B, BE ⇒ B, D ⇒ B, EFKffT ⇒ EuP, § 34a Sachkunde ⇒ Unterrichtung). Direct edges only. |
| `models/marts/skill_directory.sql` | 1–3 | **The skill directory:** one row per Skill: the ESCO skills of the pinned version (`var esco_version`, latest complete run, `int_esco__pinned_run`) plus the `sj:` seeds. `skill_kind`: ESCO transversal skills → `ueberfachlich`, other ESCO skills → `fachlich`. |
| `models/marts/skill_labels.sql` | 1 + 4 | Every German label of every Skill, one row per (concept, label): ESCO preferred/alt/hidden labels (raw table `esco_raw.labels`) and the `sj:` preferred/alt labels. The lookup Job and CV phrases are matched against. |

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
