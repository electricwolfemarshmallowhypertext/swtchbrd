# Third-party notices

The SWTCHBRD proprietary license applies to project-owned material, not third-party components. Their copyright, license grants and applicable obligations remain intact.

- [Collected license and copyright texts](frontend/public/third-party-notices.txt): verbatim package notices, identified upstream license texts and a preserved Google-derived source header. Vite copies this file to `/third-party-notices.txt` in the built application.
- [Dependency inventory](docs/legal/dependency-licenses.json): 97 npm lock entries, 63 Python lock entries and the separately downloaded embedding model. Includes source paths/URLs and notice hashes.
- [Audit scope and unresolved evidence](docs/legal/license-audit.md).

The inventory is a local snapshot, not a complete certification of the deployed Linux container. Optional platform packages, base-image components, separately downloaded model assets and external service terms must retain their own notices. Do not remove package license files or the base image's `/usr/share/doc` copyright records. Redistributing modified covered third-party files may carry additional obligations; the proprietary project license does not override them.
