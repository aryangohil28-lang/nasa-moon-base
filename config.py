"""config.py - every number that defines the habitat.  Units: mm unless noted.
Y = vault long axis, X = across, Z = up.  Entry is at the -Y end.  AI-assisted (Claude)."""

CUTAWAY_MODE = 0         # 0 intact | 1 quarter cut (+X,+Y removed) | 2 half section (+X removed)
EXPLODED_FACTOR = 0.0    # 0 assembled .. 1 exploded
EXPORT_DIR = "exports"

# ---- shield vault (research: 1.5-3 m; baseline 2 m, stretch 3 m) ----
SHIELD_T = 2000.0        # total thickness, measured at right angles to the surface
LINER_T = 300.0          # sintered inner arch
SKIN_T = 150.0           # sintered sacrificial outer skin (takes micrometeoroid hits)
INNER_HALF_W = 4480.0    # clear half width at the ground
INNER_H = 5600.0         # clear height at the crown
VAULT_L = 11000.0        # clear inside length
END_WALL_T = 2000.0
RIB_T = 150.0
RIB_PITCH = 1500.0       # printed cell walls that hold the loose fill
FOOTING_D = 500.0
RHO_SINTERED = 2400.0    # kg/m^3 (assumed)
RHO_FILL = 1600.0        # compacted loose regolith (assumed)
FRICTION = 0.6

# ---- pressurised module (the crew cannot live in the bare vault) ----
MOD_R = 2300.0           # outside radius including MLI
MOD_AXIS_Z = 2700.0
MOD_Y0 = -2000.0         # flat suit-port bulkhead
MOD_Y1 = 3800.0          # start of the domed end
DOME_D = 1150.0
MLI_T = 40.0
HDPE_T = 50.0
WALL_T = 10.0            # aluminium pressure wall
CABIN_KPA = 70.3
DECK_Z = 1500.0
SHELTER_WATER = 200.0

# ---- entry (unpressurised, bent so there is no straight line of sight) ----
DOOR_W = 1800.0
DOOR_H = 2200.0
TUNNEL_WALL = 600.0
TUNNEL_LEG1 = 3000.0
TUNNEL_LEG2 = 4100.0

# ---- laser-sintering gantry ----
RAIL_X = 7900.0          # rails at +/- this X
RAIL_LEN = 21000.0
GANTRY_Z = 9100.0        # underside of the bridge
GANTRY_Y = 2500.0        # where it is parked
TOOL_X = -2400.0

# ---- crew, power, heat (assumed loads) ----
CREW = 4
LOADS_KW = {"life support": 7.0, "thermal pumps": 1.5, "science": 4.0, "comms": 0.8, "crew": 2.2}
DARK_HOURS = 100
SURVIVAL_KW = 10.0
SINTER_KW = 40.0
SINTER_EFF = 0.5
SINTER_MJ_KG = 1.2
