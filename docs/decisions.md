# Design decisions

**Everything is worked out by BuildRight itself.** There are no keys and no calls to an outside AI service. Chat becomes a short list of commands such as "add room". Each one
is validated before it touches a plan. Chat never makes up coordinates, sizes the user did not say, or legal advice.

**The parser is built in.** It handles common requests in English and Tamil and asks when it is unsure. It was tuned on the same prompts it is scored on, so its score there is not
a fair measure of new wording.

**Speech uses the browser's own recognition.** It needs no key and no extra service. The words go into the message box, not straight to the plan,
because a misheard number would change the house. The parser accepts what speech gives: no commas, and numbers as words.

**Whole millimetres.** Geometry uses integers, so rounding cannot open a gap or an overlap. Gaps round up and the plot rounds down.

**Rooms are cut from the house, not placed in it.** Rooms are nested rows and columns with walls between them, so they cannot overlap.
Many arrangements are scored on walking routes, outside walls, room shape and size. The same request always gives the same plan.

**A new house is planned as a whole.** Bedrooms and bathrooms are shared between floors in several ways and the first good one is kept.
If not everything fits, pooja and dining are left out first and the reply says so.

**Every house has a terrace and planned stairs to it.** Until the user chooses, a one-floor house gets open steps outside, because they take no space from the rooms, and
a taller house carries its own stairs up into a small room on the roof. Open steps are straight, turn back once a floor, or, where a one-floor plot is tight, go round a pole.
A few very tight plans leave no space for any of them; the reply and the "Stairs" check then say what to change.

**Colours and finishes move nothing.** A colour set, tile or wall design is stored with the plan and drawn everywhere, but never changes a size or a wall. The 12 sets are
BuildRight's own suggestions, and "match a colour you like" is plain colour arithmetic.

**Every room needs a proper way in.** Bedrooms and bathrooms should open from the hall, dining, stairs or a passage. Walking through a bedroom,
the kitchen, the pooja room or the car space scores badly in the layout and is reported by the "Way into every room" check. One bathroom has to be
open to everyone; further ones may open from a bedroom.

**Pillars stand at wall junctions** that have a wall on every floor, at most 4.5 m apart along outer walls. They move a little to keep doors and
windows clear. This is a drawing convention, not structural design.

**Furniture, wiring and pipes are worked out, not stored.** The plan keeps only what the user chose, such as "Indian toilet" or "bed on the north wall".
Everything else is worked out again from the rooms, so it always matches the walls. The best set of places is searched for: nothing may overlap, stand in a
doorway or block a pillar, and people must be able to walk to every item. A choice that cannot fit is refused and the reply says so.

**Smaller before missing.** If a queen bed leaves no room to walk, a double or single bed is drawn and a note says why.

**Doors open towards the nearest side wall** and into the room, unless the user turns them.

**The 3D view has two looks.** Outside is the finished house. Its walls, openings, doors, stairs, car, water tank, terrace, its wall and steps, colours, plot and road width come from the plan. The
sunshades, compound wall, gate, paths, window grills, AC outdoor units, pergola, pots, name plate, curtains and plants are added for looks only, always inside the plot (the trees far behind are only a background), and the screen says so. Inside is one floor opened up, with every item from the plan in its real size, or the same floor seen at eye height (1.55 m) from a free corner of a room.
The view draws only when something moves, with fewer dots while it turns, so that a small laptop keeps up. It has not been timed on a real one.

**Every fitting is built from its real size in the plan.** A fan, bed, tap or cupboard is modelled to fill the size worked out for that room, so every plan
gets the same finish, not only a sample. Shapes and colours are examples, not products.

**Walking inside is for trying, not for editing.** Rooms, doors, stairs, furniture, switchboards and what each switch controls come from the plan. People cannot
walk through walls or furniture. Opening doors, moving a sofa and turning on lights are forgotten on leaving, and never change the plan. Walls and closed doors stop the light
of the lamps, and an open door lets it through. The TV pictures,
fan speeds and brightness of the lights are for looks, not a lighting calculation.

**Doors by the stairs open at the foot of the steps.** The space a person needs to step on or off is kept free, and no door opens on to the middle of a flight. The staircase takes 2.00 x 3.95 m.

**One list of shapes for all downloads.** DXF, PDF and PNG draw the same list, so they cannot differ.

**Every version of a plan is stored.** Undo and redo move between stored versions. Saving after an undo drops the undone ones.

**SQLite at home, PostgreSQL on a server.** SQLite needs no setup. PostgreSQL uses the Alembic migrations.

**An uploaded drawing is read by BuildRight itself, in the browser.** Walls, rooms and doors are found with its own code. PDF pages are opened with
pdf.js and printed letters are read with Tesseract, both open source (Apache 2.0) and part of the app's own files. No picture leaves the computer, and no key
or outside service is used.

**The user checks what was read before a plan is made.** Reading a sketch is a guess, so names, sizes, walls and doors can be corrected first. The rooms are then
built in whole millimetres like every other plan. If the sizes on a drawing do not agree with each other, the rooms are fitted as near as possible
and the Sizes tab shows what was used. The checks still say where the drawing breaks a rule; they do not change it.

**A car leaves a way to every door.** It is moved a little in its space when it would block one, and the app says so when a car is too big for that.

**One `.exe` for Windows.** It carries its own Python, so nothing has to be installed. The houses are kept apart from the program, so a newer `.exe` finds them.
It uses the Edge that is part of Windows for its window, which keeps the file small.

**A whole wish in the user's own words.** `ai/brief.py` turns a long message into rooms, places and things with rules written for this project, in English, Tamil or a mix. It uses no outside service.
Which room a word belongs to follows from where it stands in the sentence. A wish that is understood but cannot be drawn is named in the answer.

**A house with wishes is planned around its middle.** `geometry/compose.py` puts the hall and stairs in the middle and the other rooms on the sides asked for, tries many arrangements from a fixed seed and keeps the best.
The same words always give the same house. "Another design" uses another seed. When too much is asked for the plot, a second floor is added, unless the user wants one floor; then exact sizes, dressing corners and balconies are given up, and the answer says so.

**Nothing is turned down because its name is new.** `interior/things.py` lists about a hundred things with their sizes and where they stand. A room with any name becomes a room with that name, with furniture to match where the name is known.
A thing that is not in the list is drawn as a block under the user's own word. What is unsafe or does not fit is refused, with the nearest thing that works.

**Changes in everyday words.** `ai/everyday.py` reads sentences such as "the kitchen is too small" or "my parents are old, they need a bedroom downstairs" and answers questions about the plan. It changes the plan only through the same operations as every other request.

**A courtyard is a room without a roof.** The slab, the deck and the roof leave it open, and doors and windows may open to it. No room stands over it where the plot allows; when an upper floor does cover it, the answer says so.

**A lift goes through every floor at the same place.** It stands in the hall, and the furniture keeps a path to its door on each floor.

**A pooja built like a temple shows outside too.** With nothing above it a tower stands on the roof; with a floor above it the tower is carved on the outer wall.

**Things on the terrace keep clear of the stairs and the tank.** Water and soil are heavy, so the answer asks the user to have an engineer check the slab. A swimming pool is not put there.

**The "L shape" of a bedroom** is the bedroom with an open dressing corner around its bathroom.

## Known limits
- `BuildRight.exe` is not signed, so Windows may warn before the first start. It is for 64-bit Windows 10 and 11.
- An uploaded drawing must be a house with a rectangular outline. An L-shaped room becomes two rooms, handwriting is often not read, and furniture drawn like walls can be taken for rooms.
- Printed sizes often lose their foot mark when a picture is read (16'6" becomes 166"). The mark is worked out from the shape of the room and the other sizes. A size that does not fit them is left empty. In 12 test pictures, 66 of 72 sizes were read, 6 were left empty and none was wrong.
- In our own test drawings (plans, sketches and photos made for the test) 308 of 320 rooms were found without help. Real drawings vary more.
- Wiring and pipe lines show a sensible route, not every bend. Beams are not known, so a pipe or wire may have to move. Upper-floor drains go down outside the wall.
- The drain outside runs to the road. A septic tank, borewell, sump, rainwater pit and solar panels are drawn only when asked for, in a usual size and without pipes or wires; the engineer's page lists the first questions.
- Quantities leave out steel, cement, sand and bricks, because those depend on the engineer's design. Nothing is added for waste and no prices are given.
- Furniture has standard sizes. In the plan it moves from wall to wall, not freely by dragging.
- If extra furniture is added to a very small room, the walk-through may not let you past it.
- Rectangular plots with one road, one house, one staircase of fixed size. The slab, steps and railing need an engineer's design, and a stair round a pole is hard for older people and for carrying things.
- Paint and tile colours are examples for the screen, not a maker's shade card.
- On small or shallow plots some requests do not fit, or a bedroom can only be reached through the kitchen or car space. The check says which. A 30 x 40 ft plot has room
  for 2BHK, parking and an attached bathroom on one floor, but not for a pooja room as well.
- A large house on a tight plot can take 5 to 10 seconds to work out.
- On a very tight plot a bedroom can end up behind another bedroom, or a hall can be long and narrow. The check names the rooms.
- Only words and patterns written into the app are understood. A long or vague sentence can be misread; the answer always says what was done, and "undo" takes it back.
- A thing without a known shape is a wooden block with its name on it. Its size is a guess until the user gives one.
- Not planned: rooms under the ground, a separate entrance to an upper floor, a ceiling higher than one floor, a house turned away from its road, and a room built on the terrace (add a floor instead). The answer says so and offers what comes closest.
- A lift is a shaft of a usual size. The supplier gives the real pit, headroom and doors. It does not go up to the terrace.
- Drawings and the PDF are in English; the list to buy follows the language on screen. A room renamed in Tamil keeps its English room type there.
- The Tamil text has not been reviewed by a second Tamil speaker.
- Speech needs a browser that supports it, such as Chrome or Edge. How well it hears Tamil depends on the browser.
