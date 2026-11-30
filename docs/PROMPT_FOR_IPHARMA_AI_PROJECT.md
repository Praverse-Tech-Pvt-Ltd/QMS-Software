# Prompt to send to the "ipharma ai" project

Copy everything below the line into a session opened in the ipharma ai project.

---

I am building NexGen QMS, a separate product, and I need to reuse the data and knowledge held in this project. Do NOT change anything here. This is a read-only inventory task. Another Claude session will read your report and, if I allow it, query the database read-only.

## What I need from you

Write a single report, `IPHARMA_AI_INVENTORY.md`, in a folder I can open, and also produce the extra files listed at the end. Answer every numbered point. If something does not exist, say "does not exist" rather than skipping it. If you are unsure, say so and show how you checked.

### 1. The database
1. Engine and version (Postgres, SQLite, other), where it runs, and the name of the database.
2. Extensions in use (for example pgvector) and the vector dimensions.
3. Every table: name, row count, and every column with its type. Mark primary keys, foreign keys and indexes.
4. Rough on-disk size, and whether the database can be dumped as a file.

### 2. The FDA documents
5. How many documents are stored, split by form type (483, Warning Letter, 483 response, EIR, guidance), by year, and by drug / device / other.
6. For each document: what is kept (original file path, extracted text, page count, hash, source URL). Does each row link back to a file name in the raw folder `OneDrive_1_10-16-2026`? Explain the key I can use to join the two.
7. Text extraction: which tool was used, how scans and OCR were handled, and how many documents have no text or poor text. Is there a status field?
8. Observations: are 483s split into numbered observations? How many observation rows exist? Which fields (text, CFR citation, system, severity)?
9. CFR citations: how were they extracted and normalised (for example `21 CFR 211.68(a)`)? How many distinct citations? Give the 25 most frequent with counts.
10. Classification: is there a six-system classification (Quality, Production, Laboratory, Materials, Facilities & Equipment, Packaging & Labeling)? How was it produced (rules or model), and has any of it been checked by a person? Give any accuracy figure that was measured.
11. Firms: is there a firm table? How are firm names and FEI numbers normalised and de-duplicated?
12. Known data problems: duplicates (the same 483 filed under two folders), device 483s misfiled as drug and the reverse, the missing Warning Letter years 2017–2019, and the 753 failed Warning Letter downloads. Say which of these you already handle.

### 3. Embeddings and search
13. Which embedding model, how many vectors, which tables hold them, and how search is done (keyword, vector, hybrid, re-ranking).
14. Is there a way to run a query end to end today? Show the command or function and one real example with its output.

### 4. Knowledge
15. For each of the following, say whether it exists, where it lives (table, file or folder), how many items it holds, and whether a pharma expert has reviewed it: CFR catalogue, glossary and synonyms, SOP chunks, inspection checklists, root-cause library (PACA), "top 20 recurring issues", question trees, readiness weights, and trigger rules.
16. Any evaluation sets, gold samples or test questions, and any scores.
17. Any prompts, prompt versions and model settings in use, and which model providers are called. List the names of the environment variables that hold keys, but NEVER print the key values.

### 5. Code and how to re-run it
18. The folders and scripts that build the data (ingest, OCR, parse, classify, embed). For each: what it does, its inputs and outputs, and the command to re-run it.
19. Anything that is hard-coded to this machine or to a path, or that would break if moved.

### 6. Access for the other session
20. Tell me the safest way to give read-only access. Preferably create a `SELECT`-only database role and give me the connection string through an environment variable name, not in chat. Do not paste passwords, keys or tokens anywhere in your reply or in any file.
21. Confirm that you will not run any write, delete, re-embed or re-OCR job while doing this.

## Extra files to produce (in the same folder as the report)
- `schema.sql`: the schema only, no data (for Postgres, `pg_dump --schema-only`).
- `samples/<table>.csv`: 20 representative rows from each table. Cut any long text to 500 characters. Leave out secrets, passwords and personal contact details.
- `counts.json`: row counts for every table.

## Rules
- Read only. Change nothing.
- Never print or store secrets.
- Give exact numbers from queries you ran, and show the query. Do not estimate when you can count.
- Keep the report plain and complete rather than short.
