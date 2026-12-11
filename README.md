# Lunar regolith shielded habitat (concept)

Written with AI assistance (Claude), starting from the team's build123d model. Disclose this as your challenge rules require.

## Run it
    pip install build123d
    python assemble_base.py               # builds, tests, reports, exports exports/cut0/
    python assemble_base.py --cutaway 2   # section model, needed for the section render
    pip install bpy numpy pillow          # bpy is tied to specific Python versions (tested on 3.13)
    python render.py --view hero          # also: entry, section  (about 5 min each on 2 CPU cores)

Change numbers in `config.py`. Try `SHIELD_T = 3000` (stretch target) and read the report and tests.

## What was wrong in the first version
- `.locate()` REPLACES a position. Rails, berms, gantry, solar wings and shelter collapsed onto the centre or floor, while the script printed "all parts valid". "Valid" only means each solid is well formed, not that it is in the right place.
- There was no pressurised space, so the crew would have been in vacuum.
- One end of the vault was open to space.

## Design, outside to inside
150 mm sintered sacrificial skin, 1550 mm loose regolith in printed cells, 300 mm sintered liner,
vacuum service gap, MLI, 50 mm HDPE, 10 mm aluminium pressure wall.
The loose fill is our design inference (it avoids sintering about 800 t). It is not from a source.

## Check these before they go in the paper
- Apollo 15 and 17 were mid-latitude sites. Their 250-255 K at 1 m does not describe the south pole, which is much colder.
- A Whipple bumper placed behind metres of regolith does nothing. Here the sacrificial skin is outermost.
- Several citations in the research notes are blank. Add a real link for each claim.
- The ASI habitat announcement of 8 December 2026 checks out:
  https://www.universetoday.com/articles/nasa-and-italian-space-agency-partner-to-build-and-launch-lunar-base-habitat

## Limits
First-order estimates only. Not analysed: moonquakes, thermal stress, arch stability while printing,
radiation transport for this geometry, structural strength of the flat suit-port bulkhead, solar shading.
How the gantry places loose fill into the cells is not modelled.
