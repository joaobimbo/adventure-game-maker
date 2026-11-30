// Journey map: a reusable pacing component (no title text or assets in here).
// The room defines stops on its map; Journey_Next moves a marker (the travellers) to the next stop,
// leaving a dotted trail. Nothing can fail; the room shows a passage at each stop.

/// Clear the route and set the marker colour (r, g, b).
import void Journey_Begin(int red, int green, int blue);
/// Add a stop (room coordinates), in order; the first is where the travellers start.
import void Journey_AddStop(int x, int y);
/// Show the marker and the trail so far (call from room_Load / after Journey_AddStop).
import void Journey_Show();
/// Walk the marker to the next stop (blocking, about a second); returns its index (1..), or 0 at the end.
import int Journey_Next();
import int Journey_Current();
import bool Journey_AtEnd();
/// Forget the journey (stops and progress). Call when a journey ends: the module keeps one journey at a
/// time, so a second map in the same game would otherwise find the first one's progress.
import void Journey_Clear();
