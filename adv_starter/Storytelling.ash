// Storytelling: presentation helpers for adaptations of books (no title-specific text; see
// docs/READER-CONTINUITY.md for when to use each). Needs the Tumbleweed starter (Verbs, fonts
// TumbleText and TumbleTiny, gMain). Sizes follow the screen resolution.
// - Narrate: a block of narration in a translucent band at the top of the screen; click or key to continue.
// - Aim: a one-line reminder of the current aim, shown with the hotspot marks.
// - ShowHotspots: marks every interactive thing in the room with its name (Tab or H; give it a GUI button
//   too, so one finger can reach it).
// - Darkness and Crossfade: lighting steps inside a room.
// - NarratorMode: the player is an unseen narrator (a frame story, a close-up room); refusals are narrated.
// - Interlude, vignettes (close-ups), figures passing: see the functions below.

import void Narrate(String text);
import void SetAim(String aim);
import String GetAim();
import void ShowHotspots();
/// 0 = no darkening, 100 = black. Darkens the room and its characters, not the GUIs or text.
import void SetDarkness(int percent);
/// Fade from the current picture to a new background frame: BeginCrossfade freezes the
/// current picture and switches the frame; change tints or characters; then FinishCrossfade.
import void BeginCrossfade(int frame);
import void FinishCrossfade(int loops);
/// Turn the unseen-narrator mode on (the player is not on screen) or off (the hero is played).
import void SetNarratorMode(bool on, String refusal);
import bool IsNarratorMode();
/// Use in every interaction's final else: narrates the refusal in narrator mode, otherwise Tumbleweed's Unhandled.
import void Refuse();
/// Show a full-screen close-up (a sprite) until RemoveCloseup; used under narration.
import void ShowCloseup(int sprite);
import void RemoveCloseup();
/// Show a sprite in the room (room coordinates, top-left) until RemoveRoomImage, e.g. figures passing.
import void ShowRoomImage(int sprite, int x, int y);
import void RemoveRoomImage();
/// The same, fading in over the given frames (blocking).
import void FadeInRoomImage(int sprite, int x, int y, int frames);
/// Slide the room image to a new top-left over the given frames (blocking), optionally fading it out.
import void MoveRoomImage(int toX, int toY, int frames, bool fadeOut);

/// Between two places: darken the scene to black (blocking), read the bridging line on black, pause.
/// Call just before ChangeRoom. text may be null (a plain slow fade).
import void Interlude(String text);
/// Close-up (vignette) fading in / out over the given frames (blocking).
import void FadeInCloseup(int sprite, int frames);
import void FadeOutCloseup(int frames);
