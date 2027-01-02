# BuildRight

[![CI](https://github.com/sanjiri2318/BuildRight/actions/workflows/ci.yml/badge.svg)](https://github.com/sanjiri2318/BuildRight/actions/workflows/ci.yml)

**Plan a house in Tamil Nadu by talking to it.** Enter your plot and road, see what you may build, and describe the house in English or Tamil.
BuildRight draws a floor plan, checks it against the building rules, and shows it in 3D that you can walk through, with furniture, switches,
wiring, pipes and a list to buy. It works on its own, with no API key and no outside AI.

**[Open the website](https://build-right-pied.vercel.app)** · **[Download the Windows app](https://github.com/sanjiri2318/BuildRight/releases/latest)**

![The finished house in 3D](docs/screenshots/3d-outside.png)

| | |
|---|---|
| <img src="docs/screenshots/plan.png" alt="Plan with rule checks" width="100%"> **Plan with rule checks** | <img src="docs/screenshots/wiring-switches.png" alt="Wiring with working switches" width="100%"> **Wiring with working switches** |
| <img src="docs/screenshots/walk-hall.png" alt="Walking inside the house" width="100%"> **Walking inside the house** | <img src="docs/screenshots/upload.png" alt="Checking an uploaded drawing" width="100%"> **Your own drawing, read and checked** |
| <img src="docs/screenshots/colours.png" alt="Colour sets" width="100%"> **Colour sets, tiles and wall designs** | <img src="docs/screenshots/tamil.png" alt="BuildRight in Tamil" width="100%"> **English and Tamil** |

> BuildRight is for early planning. It does not replace a licensed engineer or architect, and it does not design structure.

## Contents
[Start](#start-it-on-windows) · [What it does](#what-it-does) · [Upload a drawing](#upload-your-own-drawing) · [Colours](#colours-tiles-and-designs) ·
[Walk inside](#walk-inside) · [Chat](#chat) · [Exact sizes](#how-exact-are-the-sizes) · [Rules](#rules) · [How it is built](#how-it-is-built) · [Work on the code](#work-on-the-code)

## Start it on Windows
Download `BuildRight.exe` from the [latest release](https://github.com/sanjiri2318/BuildRight/releases/latest) and double-click it. It is one file with everything inside: nothing to install, and no internet needed. BuildRight opens in its own window,
and closing that window closes it. The first start takes a little longer. Create an account and enter your plot.

Windows may say "Windows protected your PC", because the file is not signed with a paid certificate. Choose "More info", then "Run anyway".

Accounts and houses stay on your computer, in `%LOCALAPPDATA%\BuildRight\data`. Back up that folder to keep them. If you used `start.bat` before,
the first start copies the houses you saved then, as long as `BuildRight.exe` is in the same folder as `start.bat`. From then on the two keep separate lists.

`start.bat` still works for developers. It needs [Python 3.11 or newer](https://www.python.org/downloads/), and shows the code in this folder instead
of the copy inside the `.exe`. To make a new `.exe` after changing the code, see [windows/README.md](windows/README.md).

### On Mac or Linux

    cd backend
    python3 -m venv .venv && . .venv/bin/activate
    pip install -r requirements.txt
    python -m uvicorn app.main:app

## What it does
- Shows the buildable area first: front, side and rear gaps, floor area and number of floors.
- Draws a whole house from one message, on up to three floors, with stairs, passages, doors, windows and pillars.
- Understands a whole wish in your own words: which room goes left or right, open kitchen, temple-like pooja, wooden stairs, bedrooms with their own bathroom, dressing corner and balcony, exact room sizes, family size or vastu.
- Designs what stands around the house too: garden, pond, fountain, swing, statues, gazebo, pool, and on the terrace a fountain, a swing or plant beds.
- Gives different houses different designs: traditional, modern, classic, minimal or tropical. Say "show me another design" for a new one.
- Reads a plan you already have: upload a rough sketch, a photo or your engineer's drawing, and it becomes a neat plan with wiring, pipes and 3D.
- Takes typing or speech: press the microphone in the chat and talk in English or Tamil.
- Changes the plan by chat or buttons: add, remove, move, swap, resize and rename rooms; doors, door swing and windows; undo and redo.
- Checks 13 points after every change and says why, with the source.
- Lists every size to the millimetre: rooms, walls, pillars, doors and windows.
- Gives every house a terrace with a 1.2 m wall round it, and plans real stairs to it. It asks whether you want them inside or outside the house.
- Suggests 12 sets of paint colours. One click shows the whole house in a set. You can also change single colours, or match a set to a colour you like.
- Lets you choose floor tiles, wall tiles, the design of one wall, false ceilings and lights for each room, and the front strip, railing, terrace floor and car way outside.
- Furnishes every room: beds, cupboards, TV unit, sofa, dining table, kitchen counter, toilet, shower and basin, placed clear of doors, windows and pillars.
- Lets you choose the kind: western or Indian toilet, bed size, hinged, sliding or open cupboards, car type (hatchback, sedan, SUV, 7-seater, 4x4 or jeep), TV slab or cabinet, kitchen shape, false ceiling, modular or smart switches.
- Shows which way each door opens, and lets you turn it inside or outside.
- Draws switchboards, ceiling, spot, strip and wall lights, fans, sockets, wiring circuits, water pipes and drains, and counts them.
- Makes a list to buy that opens in Excel. Type the rates and it adds up the cost.
- Makes a page for the licensed engineer, architect, electrician and plumber to confirm and sign.
- Shows the same plan in 2D and 3D: the finished house from outside in your colours, by day or in the evening, each floor from inside, and the view standing in any room.
- Lets you walk inside the house like a game: open the gate and doors, use the switches for lights and fans, the TV remote, taps, fridge and cupboards, move the sofa, and climb the stairs to the terrace.
- Works the switches on the 2D wiring drawing too: click a switchboard, and its lights glow and its fans turn.
- Downloads a CAD file (DXF), a report (PDF), a picture (PNG) and the list to buy (CSV).
- Keeps your projects behind a login.

## Upload your own drawing
Click "Upload a plan drawing". A picture (JPG, PNG, WebP) or a PDF works, with or without measurements.

1. Drag the four corners to the outer walls of the house. This also straightens a photo taken at an angle.
2. BuildRight finds the walls, rooms and doors, and reads printed room names and sizes. Correct anything it got wrong: tap a room to change
   its name or size, drag a wall, divide or join rooms, and add or remove doors.
3. Tap the side where the road is, add a drawing for the next floor if there is one, and press "Make my plan".

A size you type or the drawing gives is kept to the millimetre when all the sizes agree. Without sizes, the rooms keep their shape and are fitted to your plot.
After that it is a normal plan: change it by chat, see the wiring and pipes, and walk inside. You can also press "No drawing" and divide a rectangle into rooms yourself.

The drawing is read on your own computer and is not sent anywhere. It is read best when it is clear, seen from straight above and has dark walls.
Handwriting is often not read, L-shaped rooms become two rooms, and furniture drawn with thick lines can be taken for walls, so check the rooms before you go on.

## Colours, tiles and designs
Open the Colours tab. Click a set to see the whole house in it, or scroll down for your own colours, the outside of the house, and the
tiles, wall design, ceiling and lights of each room. Tiles are drawn in their real size, and the list to buy counts them.
Colours on a screen differ from real paint, so try a sample on the wall first.

![The same house in the evening](docs/screenshots/3d-evening.png)

![The terrace](docs/screenshots/3d-terrace.png)

## Walk inside
Click 3D, then "Walk inside". It works for every house you plan.

| To do this | On a computer | On a phone |
|---|---|---|
| Walk | W A S D or the arrow keys | The pad on the screen |
| Look around | Click once, then move the mouse, as in a game | Swipe |
| Use something | Put the cross in the middle on it and click, or press E | Put the cross on it and press "Use", or tap it |
| Free the mouse | Escape | |
| Leave | "Back to the plan", or Escape again | "Back to the plan" |

The rooms, doors, stairs, furniture and switchboards are the ones in your plan. Moving the sofa here is only for trying: it does not change the plan.
The shapes and colours of the furniture and fittings are examples, not products.

![At the gate](docs/screenshots/walk-gate.png)

## Chat
Some things to say: "2BHK with an Indian toilet", "sliding cupboards", "put the bed on the north wall in bedroom 2", "false ceiling in the hall",
"add a study table to bedroom 1", "bathroom 1 door should open outside".

Colours, tiles and the terrace work the same way: "paint the house sky blue", "marble floor in the hall", "brick wall in bedroom 1",
"steel railing on the terrace", "put the terrace stairs inside the house".

BuildRight understands these requests with its own code, in English and Tamil. It needs no key and calls no outside service.

You can also describe the whole house in one go. For example:

> 3BHK with wide car parking and a garden around the house. A Buddha statue in the middle of a pond and a swing behind it. On the left a pooja room like a temple, on the right an open kitchen.
> Wooden stairs, with a Sai Baba statue between the kitchen and the stairs. On the first floor two master bedrooms with attached bathroom and a balcony opposite the door.

The answer names every wish that is in the plan, and says what did not fit or cannot be drawn.

Ask for almost anything: a lift, a courtyard, a skylight, solar panels, a shop, a music room with a piano, an aquarium, a badminton court, a cow shed. A room can have any name.
A thing BuildRight has never heard of is drawn as a block with the name you gave it, and "throne 4 x 2 feet" sets its size.

After that, change the house in everyday words:

> the kitchen is too small · swap the kitchen and bedroom 1 · we have 3 cars · my parents are old, they need a bedroom downstairs · I don't want the balcony · show me a different one

You can also ask about it: "how big is the hall", "where is the kitchen", "is there any problem". Some things are not planned, such as rooms under the ground. The answer says so and offers what comes closest.

### Speaking
Press the microphone, allow it when the browser asks, and talk. Your words appear in the message box so you can correct them, then press Send.
The language follows the English/Tamil switch. Use Chrome or Edge, with the internet on. The browser turns the speech into text, and it may send the
sound to its maker's service to do that. BuildRight itself never receives or stores the sound.

## How exact are the sizes?
The plan is worked out in whole millimetres. Rooms and walls add up to the outside size of the house exactly, and
pillars stay clear of doors and windows and line up on every floor. 2D, 3D, the tables and the downloads all use the same numbers.
The tests check this on 1,000 random plans.

Walls are 230 mm outside and 115 mm inside. Pillars are drawn 300 x 230 mm. Those pillar sizes are a usual starting size,
not a load calculation: an engineer sets the final size and steel after a soil test.

## Rules
Values are in `backend/app/rules/values/tn_2019.yaml`, each with its source. [docs/rule_sources.md](docs/rule_sources.md) says
what was read directly, what was not, and what is not covered. Confirm with your local office before you build.

## Furniture, wiring and pipes
[docs/interior_sources.md](docs/interior_sources.md) lists where each size comes from and which values are only planning choices.
The wiring and pipe drawings are a starting point for the licensed electrician and plumber, not a design to build from as it is.

## How it is built
```mermaid
flowchart LR
  user([Chat, buttons or an uploaded drawing]) --> web[React web app<br>2D, 3D and walk]
  web --> api[FastAPI]
  api --> chat[Chat: English and Tamil<br>to editing commands]
  chat --> ops[Editing commands]
  api --> ops
  ops --> geo[Geometry<br>rooms, walls, pillars, doors, stairs]
  geo --> rules[Rule checks<br>TNCDBR 2019]
  geo --> inside[Furniture, wiring, pipes]
  inside --> out[DXF, PDF, PNG, CSV]
  api --> db[(SQLite or PostgreSQL)]
```

The chat turns a sentence into commands, and the geometry code works out the plan in whole millimetres. The checks, the 2D and 3D views and the downloads
all read that one plan, so they cannot differ. The reasons behind the main choices are in [docs/decisions.md](docs/decisions.md).

## Work on the code
| Folder | What is in it |
|---|---|
| `backend/app/geometry` | Room arrangement, walls, pillars, doors, windows |
| `backend/app/rules` | Rule values and checks |
| `backend/app/interior` | Furniture, wiring, pipes, quantities |
| `backend/app/ops` | Editing commands, and planning a whole house |
| `backend/app/ai` | Chat |
| `backend/app/export` | DXF, PDF, PNG, CSV |
| `windows` | Makes `BuildRight.exe` |
| `frontend/src` | React web app, built into `backend/app/static` |

    cd backend && pip install -r requirements-dev.txt && python -m pytest -n auto && ruff check .
    cd frontend && npm install && npm run build && npx playwright install chromium && npm run e2e

For the browser tests, set `PYTHON` to the Python that has the backend packages if it is not the default one.
`npm run dev` serves the web app with live reload while the backend runs. API pages: http://127.0.0.1:8000/docs.
Score the chat on the saved prompts with `python -m tests.ai_eval.run`, and see which ones it misses.

With Docker and PostgreSQL: put `DB_PASSWORD` and `BUILDRIGHT_SECRET` in a `.env` file here, then `docker compose up --build`.

### As a website
BuildRight runs on Vercel's free plan: import this repository there with `backend` as the root directory, then connect a Neon database under Storage and
deploy again. The settings are in `backend/vercel.json`. Any other host with Python and PostgreSQL works too: set `BUILDRIGHT_DB` to the address of the
database, and `BUILDRIGHT_SECRET` to a long random text if you want your own key for logins.

Ten wrong passwords for an email stop its logins for 15 minutes, an account keeps up to 30 houses, and anyone can delete their own account with everything
in it. There is no "forgot password" yet, because that needs a service that sends emails.

### Branches and releases
- `main` always works and is what the website shows: the tests run on every push and pull request. `develop` is for new work, which goes to `main` with a pull request.
- A tag such as `v1.1` builds `BuildRight.exe` on GitHub, starts it there as a test, and adds it to the [releases](https://github.com/sanjiri2318/BuildRight/releases).

## Limits
Read [docs/decisions.md](docs/decisions.md#known-limits) before relying on a plan. In short: rectangular plots with one road, up to three floors, and no structural design.

## Licences of others
BuildRight uses open-source software, listed in [THIRD_PARTY.md](THIRD_PARTY.md).
