# Evolving roadmap

The roadmap is a working hypothesis, not a feature contract. Priorities can change after experiments and real usage. Keep the current checkpoint stable and document why a direction changes.

## Now — establish the baseline

- [x] Prepare the sanitized v0.9.0 source baseline with the desktop and Blender workers.
- [x] Exclude personal data, settings, model weights, credentials, generated assets, and private project material.
- [x] Document setup, dependency ranges, offline tests and the optional Blender smoke test.
- [x] Re-run the regression suite and real Blender smoke test; document skipped and unverified checks.\n- [ ] Verify a fresh dependency installation and local Windows GUI, Ollama and preview behavior.
- [ ] Tag a reproducible baseline once installation and tests are verified.

## Next — learn from actual use

- Improve evaluation reproducibility: model and runtime metadata, prompts, parameters, counts, errors and repeated runs.
- Validate pause/resume, persistence and recovery during real local research runs.
- Improve UI usability and responsiveness where hands-on testing identifies problems.
- Exercise the creative pipeline with small original examples; keep geometry and output validation explicit.
- Add lightweight automated checks when the baseline can be installed reliably.

## Later — only if the evidence supports it

- Additional local model backends and evaluation suites.
- More advanced local context retrieval and analysis.
- Reusable procedural asset workflows.
- Packaging and distribution improvements.

## How we develop

1. **Pick one outcome.** Write a meaningful problem, expected behavior, and test or observation. Open an issue only when it helps track work.
2. **Work from the current Git baseline.** Keep main usable. For substantive changes, use a short branch (e.g. `feature/eval-repeatability` or `fix/queue-resume`).
3. **Implement and inspect.** Use AI assistance where helpful. Review the diff, changed assumptions, security boundaries, and unnecessary complexity. Keep changes small and coherent.
4. **Verify.** Run relevant offline tests and explicitly record any skipped checks, local model or Blender dependencies, manual tests and observed limitations. Do not equate generated code with working code.
5. **Commit logically.** Use messages such as `Fix resume after interrupted evaluation`. Merge verified changes without discarding meaningful history. Do not fabricate or backdate commits.
6. **Keep the user in control.** The project owner sets direction and accepts behavior changes; AI can propose implementation details, tests and documentation. Explain key design decisions, risks and commands as part of the handoff.
7. **Checkpoint and review.** Update this roadmap when priorities change. Use version tags/releases for verified checkpoints rather than treating every experiment as a release.

The working tree on the owner's machine and the GitHub version should be reconciled before new work. Pull or fetch first, review uncommitted changes, and never overwrite local work or publish private files silently. Keep `main` as the default branch and retain feature-branch history when integrating changes.

