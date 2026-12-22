# Blockers

| Blocker | Impact | Status |
|---------|--------|--------|
| No founder authorization for public deploy or paid APIs | Cannot publish or buy data/LLM services | Open, by design |
| No licensed live review feed | MVP uses synthetic demonstration data and user-authorized imports | Open |
| Draft Origin repo still has a placeholder name | Founder should choose a permanent repo name before `publish-repo` | Open |
| Private GitHub sync to `https://github.com/anishvall/gapscout` | Requires founder/GitHub credentials; this run did not push to GitHub | Open |
| Classifier evaluated only on a 40-example synthetic holdout | Real-world accuracy is unknown | Open |
| JWT in localStorage | Acceptable for local MVP; harden before production | Open |

No blocker currently prevents local MVP use.
