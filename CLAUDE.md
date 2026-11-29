# Claude entry point

Read and follow `AGENTS.md` and `docs/AGENT-WORKFLOW.md` in this repository. They are the authoritative maker workflow for this project; apply the user's current instructions and any platform-level rules as well. Use the portable specialist responsibilities in `adv_starter/docs/SPECIALISTS.md`; the `.codex/agents/` files are optional adapters, not a dependency.

When the user supplies a book and asks to start, create the separate game repository as documented, then read the complete source and produce the proposed storyboard for review. Do not assume approval or publish. If your environment does not support sub-agents or concurrent tasks, perform the needed specialist responsibilities sequentially and report what actually ran. If the game source is missing after cloning, follow the source and SHA-256 restoration instructions in the portable workflow.
