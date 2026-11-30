// Reveal in stages: a reusable minigame component (no title text or assets in here).
// A room starts nearly dark; each call to Reveal_Next lightens it one step towards the end level.
// The room script owns the passages, layers and hotspots for each stage. Nothing can fail.

/// Start a reveal of `stages` steps, from `startDarkness` to `endDarkness` percent (see SetDarkness).
import void Reveal_Begin(int stages, int startDarkness, int endDarkness);
/// Advance one step; returns the stage reached (1..stages), or 0 if the reveal was already complete.
import int Reveal_Next();
/// The current stage (0 = nothing seen yet).
import int Reveal_Stage();
import bool Reveal_Done();
/// Re-apply the current darkness (call from room_Load when returning to the room).
import void Reveal_Restore();
