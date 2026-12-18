# Loading the documentation additions: procedure for approval (2026-12-18)

Written for the operator. **Prepared only. Nothing in this document has been run.** It touches production (LXC 50011) and the embeddings host, so it needs
your separate approval for each of the two, as you said. The files are in `~/homelab-model-tests/ladder/docs-additions/rag-additions/` (38 pages, 908 chunks by the
service's own chunker: apt-cacher-ng 152, ansible-core 452, ansible-community-docker 244, datastores 60).

## What the service does (from its README on `work/docs-rag-vendor`)

- Vendor files live in `/opt/mcp-utility-stack/vendor-corpus` on the LXC (bind-mounted read-only at `/vendor-corpus`), with a manifest.
- Embedding is run by hand: `docker exec docs-rag-mcp python -m docs_rag_mcp.ingest_vendor [--dry-run] [--component ID]`. It is resumable, skips unchanged files by hash, and
  **only a run with no `--component` and no `--max-files` deletes entries for files that left the manifest**. The startup reindex never touches vendor rows.
- Embeddings come from the embeddings server, which is the GPU use you have not authorised.

## Approval 1: production write (LXC 50011)

- **Node and classification:** the node hosting LXC 50011 (production; I have not yet read which wrapper applies, `terraform/PRODUCTION_NODES` and `docs/reference/production-credentials.md` decide at that point); write.
- **Exact objects:** copy the 38 files into `/opt/mcp-utility-stack/vendor-corpus/vendor/...` (new paths only, nothing overwritten: the check is that none of the 38 paths exists first); add 38 entries to the corpus manifest.
- **Commands:** read-only first: list the vendor-corpus directory, read the manifest and `list_components`; then `tar` the 38 files into place; merge the manifest entries (existing entries unchanged; I would diff before and after); `ingest_vendor --dry-run`.
- **Exclusions:** no other directory, no deploy, no restart of the service, no change to the service's code or configuration, no run of `ingest_vendor` without `--component`.
- **Before and after record:** the `list_components` output and chunk counts of every component, and the SHA-256 of the manifest, saved before the write.

## Approval 2: GPU embedding

- `ingest_vendor --component apt-cacher-ng`, then `ansible-core`, `ansible-community-docker`, `datastores`, each after its dry run. 908 chunks in all; the four runs use only the embeddings server.
- **Before I ask for this, I need to know what the embeddings host is running.** If it shares the Framework with the GLM boot model or a Gufo session, I will only run it when no scored run is active, and I will not load a second large model. I have not looked; it is a read-only question for the Framework.
- **Order matters for a datastores caveat:** `datastores` already holds MariaDB, Valkey and Redis pages; the new files add three under new paths (`90-docker-library/`, `91-postgresql-16-html/`). Nothing there is replaced.

## Check after loading (read-only, no GPU beyond the embedding of each query, as in every earlier run)

1. `python3 ladder/doc_coverage.py https://docs-rag.lab.gibbsgreatly.xyz/mcp <out>`: the 14 needs that were missing should now be found (the aim: level 1 at least 10 of 11, level 2 at least 10 of 11).
2. `python3 harness/retrieval_task09.py ...` before and after: Authentik task 9's rankings should not move. If they do, the new Ansible module pages are changing earlier results' conditions, and every comparison with the earlier runs has to say so.
3. `list_components` and counts equal the saved record plus the four components' additions.

## Rollback

Delete only what was added: `DELETE FROM doc_chunks WHERE file_path LIKE ANY (ARRAY['vendor/apt-cacher-ng/%', 'vendor/ansible-core/90-ansible-doc-cli/%', 'vendor/ansible-community-docker/90-ansible-doc-cli/%', 'vendor/datastores/90-docker-library/%', 'vendor/datastores/91-postgresql-16-html/%'])`,
remove the 38 files, restore the saved manifest. These are the only rows and files the load creates, by construction.

## Decision for you on corpus drift

The corpus is a variable in every comparison. Loading changes it for all later runs. I recommend recording the date, the counts and the manifest hash as "corpus 2" and treating all
ladder runs and any later Authentik run as corpus 2, and saying so in every result. Earlier Authentik runs stay "corpus 1".
