# License and ownership audit

Date: November 30, 2026. Baseline: `5f5ef940d2f2af3b4ec3d3817ec33f714558d74f`.

## Repository and historical evidence

Reviewed the tracked tree, reachable Git history (17 commits), contributor summary, dependency manifests/locks, locally installed package metadata and license texts, Dockerfile, and embedding-model download configuration. No existing root LICENSE/NOTICE/COPYING file or historical license-named path was found in reachable history. No existing third-party notice was removed or relicensed. This review does not cover unreachable/deleted remote history or establish the origin of every source line.

Git records one author identity, Electric Wolfe Marshmallow Hypertext. No contributor assignment, employer IP assignment or other chain-of-title document was found in tracked files. The user expressly supplied the Antiparty, Inc. ownership statement and instructed its publication. The new LICENSE reproduces that supplied text. **Antiparty's legal ownership is asserted by the user, not independently confirmed by this audit.** Assignment/ownership records are needed to verify that point. Third-party components are not claimed as Antiparty property.

## Dependencies and preserved notices

The [inventory](dependency-licenses.json) records 97 npm packages from `frontend/package-lock.json`, 63 installed Python distributions matching `requirements.lock.txt`, and the BGE embedding model. This includes direct/transitive and development dependencies; it is not a statement that every listed package is shipped to browsers. Python entries were checked against installed versions. npm platform packages absent on Windows are explicitly marked `installed: false`.

Recorded license families include MIT, Apache-2.0, BSD variants, ISC, 0BSD, MPL-2.0, PSF-2.0, MIT-CMU and bundled dependency terms. `py_rust_stemmers` lacks a license identifier in installed metadata; its included LICENSE is MIT. certifi and tqdm include MPL terms; lightningcss and its platform packages are marked MPL-2.0. These third-party terms remain separate from SWTCHBRD's proprietary terms. This audit does not claim that a proprietary root license resolves third-party distribution obligations.

Available installed LICENSE, COPYING, NOTICE and copyright files were copied into [the notice bundle](../../frontend/public/third-party-notices.txt), preserving their text. The inventory records source paths and SHA-256 hashes. Missing local texts for flatbuffers, loguru, tokenizers, Buf protobuf and the Rolldown binding were supplemented from identified upstream sources. Tagged sources are distinguished from current upstream sources; current upstream notices do not prove exact-version provenance. Buf's installed Google-derived BSD source header is included alongside its Apache license.

The model downloader selects `Qdrant/bge-small-en-v1.5-onnx-Q`; its [official model card](https://huggingface.co/Qdrant/bge-small-en-v1.5-onnx-Q) identifies MIT and its BAAI origin. The current FlagEmbedding upstream MIT license is included. Model weights remain separately downloaded and ignored by Git; the downloaded revision's precise notice provenance was not independently certified.

## Distribution and remaining limits

The notice bundle is a Vite public asset, so normal production builds preserve it at `/third-party-notices.txt`. The Dockerfile also copies the project LICENSE and third-party notice index into the application image. Existing package and base-image licenses remain untouched.

At the initial license audit, the Dockerfile installed `requirements.txt`, not the Windows lock. The subsequent engineering correction pins Linux runtime versions in `requirements-linux.lock.txt` and records an evaluated-image dependency manifest in the [correction evidence](../evidence/audit-corrections-20261130.json). This engineering inventory does not replace a license reconciliation for the Linux image. No running-VPS package inventory, base-image copyright audit or paid service-terms audit was performed. Optional npm platform binaries absent locally have lockfile license metadata but were not inspected byte-for-byte. Before distributing container images or dependency/model bundles, reconcile the notices against that exact artifact and retain any applicable source-availability obligations. Do not call this a complete legal-compliance certification.

GitHub's platform permissions remain governed by its [Terms of Service](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#d-user-generated-content); the supplied license expressly preserves that exception. Adding this notice does not establish retroactive ownership or revoke independently granted third-party rights.

No application provider calls, deployment or live acceptance tests were performed for this change.

## Validation

TypeScript and production frontend build passed. The built notice asset matches the 860,456-byte source bundle byte for byte (SHA-256 `98eb7b8881dada529e1001856834b029ecd053b8e50a2be299140517a9cfc7f7`). Configured-secret scan found no matches in the changed files. The existing large-JavaScript-bundle warning remains. No Docker image was built or deployed for this notice-only packaging change.

The collected upstream texts intentionally retain original line endings and whitespace; Git whitespace warnings in that asset are not silently corrected. Project-authored files pass the whitespace check.
