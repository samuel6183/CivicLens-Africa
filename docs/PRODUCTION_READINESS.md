# Production readiness and release guide

## Understand the environments
| Stage | Purpose | Evidence needed |
|---|---|---|
| Local learning | Run notebooks and synthetic examples | All cells execute and assertions pass |
| Automated test | CI on every change | Independent clean runner succeeds |
| Staging | Production-like isolated dependencies, controlled data | Integration, authorization, recovery, load and user acceptance |
| Production | Authorized users and real approved data | Signed release decision, verified deployment, monitoring and rollback |

A green test is necessary, not sufficient. Production requires real infrastructure, owners, permission, privacy and security checks, documented service limits and a rollback. The notebook neither deploys nor grants production access. Never put secrets or private data into source control. The application owner sets and records concrete acceptance thresholds; without measurements or authorization the gate remains open.

## Current boundary
Source-backed public-data prototype; README records a past failed Pages deployment. Current public service must be verified rather than assumed.

## Project-specific promotion steps
1. Install repository requirements; run Python tests and JS tests. Run backend ingestion and FastAPI locally as documented in README.
2. Inspect official publication source, unit, provenance and historical vs outlook status. Generate an economic snapshot in an isolated output directory; run `python -m backend.release_gate <snapshot-directory>`. The required IMF series must share one batch.
3. Validate official debt arithmetic and contiguous-year forecast coverage. Keep IMF outlook distinctly labelled from Treasury PPG debt and historical observations. Document revisions.
4. Verify GitHub Pages workflow eligibility and live URL; stage new snapshot with atomic publication. If api/source refresh fails, retain last valid snapshot and show freshness/coverage rather than invent values.
5. For a backend deployment, build Docker image, configure HTTPS, datastore backup, resource limits, error monitoring, read-only endpoints and source attribution. Check actual hosted page on desktop/mobile before release.

## Monitoring and rollback
Publication gate pass, retrieval age, source availability, report links, data definition, historical/outlook separation, broken dashboard requests. Block new publication on incomplete critical sources; preserve last approved static data and previous deployment.

## Release sign-off (not yet granted by this guide)
- [ ] Data owner and use authorization
- [ ] Dependency and deployment review
- [ ] Isolated integration and failure-path acceptance
- [ ] Security and privacy assessment proportional to system risk
- [ ] Backup and restoration tested
- [ ] Monitoring, alert owner and rollback instructions tested
- [ ] Staging evidence recorded, production owner approves exact version
