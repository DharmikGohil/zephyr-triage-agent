# Limitations

- **Titles only.** The dataset has no issue bodies, so the scores are for titles. Live issues include a body, which is used for hardware lookup and by the model, but its effect is not measured.
- **Old issues, new area map.** Issues are from releases up to 3.3, while areas come from today's `MAINTAINERS.yml`. Files that have moved since then can lose a label.
- **Only fixed issues.** Questions, feature requests and unfixed bugs are not in the data.
- **Duplicate detection is not measured.** No list of true duplicates was available. At the 0.6 threshold it flagged none of the 388 dev and test issues.
- **Platform labels are not scored.** The data records a platform only when the fix touched platform files, so a correct label often counts as wrong. An early attempt gave 25%, which says more about that gap than about the lookup.
- **Confidence is a share, not a probability.** 60% means 60% of the evidence, not a 60% chance of being right.
- **One shared token**, not OAuth. `StaticTokenVerifier` is the place to add a real token check.
- **Documentation is from the latest version**, which may not match the reporter's release.
- **The demo shows the version without a language model**, which is the one the scores are for.
- **It cannot tell when a title is not about Zephyr.** It ranks areas for any text that shares a word with its data, so "My phone battery drains fast" gets USB with 67% of the evidence.
