// PlaytestJump: jump to any room while playtesting, with the story set up as if played up to it.
// Testing a late scene should not mean replaying the whole game. Works only in debug builds (the AGS
// DEBUG macro): a released game has no jump. No title text.
//
// 1. At game_start, register each room's entry point (where the player stands on arrival):
//      PlaytestJump_Entry(3, 880, 450);      // x, y; use 0, 0 for close-up / narrator rooms
// 2. In the global script, write the story so far for a room (flags, inventory) - a module cannot call
//    the game's functions, so the game owns this part:
//      void StorySoFar(int room) { if (room >= 5) CompanyVisited = true; if (room >= 9) player.AddInventory(iRivets); }
// 3. In on_key_press (Ctrl+J here, any key you like):
//      if ((mod & eKeyModCtrl) && keycode == eKeyJ) { int r = PlaytestJump_Ask(); if (r > 0) { StorySoFar(r); PlaytestJump_Go(r); } }
//
// Jumping back to a room already played in this session finds it as it was left; restart for a clean run.

/// Register where the player stands on arriving in a room (call once per room, at game_start).
import void PlaytestJump_Entry(int room, int x, int y);
/// Ask for a room number (lists the registered rooms); returns it, or 0 if cancelled, unknown, or not a debug build.
import int PlaytestJump_Ask();
/// Go to a registered room at its entry point.
import void PlaytestJump_Go(int room);
