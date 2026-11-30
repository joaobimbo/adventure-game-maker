// SceneFX: stress for a scene in danger (an attack, a storm, a fire, a collapse), drawn in code and running
// continuously, also under blocking narration and speech (repeatedly_execute_always). No title text.
// Built for the attack in Heart of Darkness: a tremor that grows with the danger, jolts at the worst
// moments, projectiles in a steady stream with bursts, debris flying, smoke drifting, muzzle flashes;
// and everything stopping dead when the danger ends (the silence after is part of the effect).
//
//   SceneFX_SetSource(900, 50, 980, 290, -1);   // projectiles come from the right edge, flying left
//   SceneFX_SetIntensity(1);                    // tremor + projectiles
//   Narrate("...");                             // keeps running while the text is read
//   SceneFX_Burst(5);                           // a volley and a jolt at a key moment
//   SceneFX_SetIntensity(3);                    // + flashes, smoke, debris
//   SceneFX_Stop();                             // silence; the smoke thins away
//
// Intensity: 0 off; 1 tremor and projectiles; 2 + flashes and smoke; 3 + debris and a stronger stream.
// Defaults are drawn (an arrow, a leaf, a smoke cloud); pass your own sprites with SceneFX_SetSprites.
// The tremor shakes the room viewport by a few pixels (GUIs stay still). Stops on leaving the room.

/// Where projectiles appear (room coordinates, a rectangle) and which way they fly (-1 left, +1 right).
import void SceneFX_SetSource(int x1, int y1, int x2, int y2, int direction);
/// The area smoke rises from (room coordinates).
import void SceneFX_SetSmokeArea(int x1, int y1, int x2, int y2);
/// Your own sprites (0 keeps the drawn default): a projectile pointing left, a piece of debris, a smoke cloud.
import void SceneFX_SetSprites(int projectile, int debris, int smoke);
import void SceneFX_SetIntensity(int level);
import int SceneFX_GetIntensity();
/// A volley of n projectiles at once, with a jolt.
import void SceneFX_Burst(int count);
/// A flash of light (a shot, lightning), with smoke at intensity 2+ and a small jolt.
import void SceneFX_Flash();
/// A strong shake for the given frames (a crash, an explosion).
import void SceneFX_Jolt(int frames);
/// Everything stops at once; smoke already in the air thins away.
import void SceneFX_Stop();
