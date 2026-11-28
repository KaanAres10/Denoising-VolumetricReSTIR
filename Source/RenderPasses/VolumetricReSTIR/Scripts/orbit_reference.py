# A path-traced reference for every pose of capture_orbit.py's orbit (user-asked 2026-11-28: the reference beside
# the README's orbit videos). The same camera path -- VR_ORBIT_DEG about VR_ORBIT_CENTER at the start camera's height
# and radius, VR_FRAMES poses -- and correlation_pose.py's reference graph (brute-force volumetric path tracing,
# mBaselineSamplePerPixel = VR_SPP, Kahan accumulation). At each pose the camera move resets the accumulator, VR_PER_POSE
# frames are rendered and the last (their average) is captured.
#
#   VR_SCENE=bunnyswarm   VR_DISPLAY=960x540   VR_FRAMES=240   VR_ORBIT_DEG=-90   VR_ORBIT_CENTER=x,y,z
#   VR_PER_POSE=64        VR_SPP=16            VR_OUT_DIR=<where>   VR_TAG=<prefix>   VR_FIRST=0 VR_COUNT=<poses>
#
# Writes <TAG>.Accum.output.<frame>.exr per pose, and <TAG>.poses.json mapping each captured frame to its pose.
import json
import math
import os
import sys

_HERE = r"C:\research\Denoising-VolumetricReSTIR\Source\RenderPasses\VolumetricReSTIR\Scripts"
try:
    _HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    pass
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from falcor import *
import vr_graph as vr

vr.bind(m)

NAME = vr.env("VR_SCENE", "bunnyswarm")
W, H = vr.env_size("VR_DISPLAY", (960, 540))
POSES = vr.env_int("VR_FRAMES", 240)
PER_POSE = vr.env_int("VR_PER_POSE", 64)
DEGREES = vr.env_float("VR_ORBIT_DEG", -90.0)
CENTER = tuple(float(v) for v in vr.env("VR_ORBIT_CENTER", "-1,19,1").split(","))
FIRST = vr.env_int("VR_FIRST", 0)
COUNT = vr.env_int("VR_COUNT", POSES - FIRST)
OUT_DIR = os.environ["VR_OUT_DIR"]
TAG = vr.env("VR_TAG", "ref")

scene = vr.load_scene(NAME)
m.scene.animated = False
m.scene.camera.animated = False
params = {"mInitialLightSamples": 1, "mFinalLightSamples": 1, "mBaselineSamplePerPixel": vr.env_int("VR_SPP", 16)}
g = RenderGraph("orbit_reference")
restir = vr.add_restir(g, scene, render=(W, H), reference=True, mParams=params)
g.markOutput(vr.add_accumulator(g, restir + ".accumulated_color"))
m.addGraph(g)
m.resizeSwapChain(W, H)
m.ui = False
vr.pin_clock(30)

cam = m.scene.camera
cx, cy, cz = CENTER
p = cam.position
radius = math.sqrt((p.x - cx) ** 2 + (p.z - cz) ** 2)
height = p.y
a0 = math.atan2(p.z - cz, p.x - cx)
step = (DEGREES * math.pi / 180.0) / max(1, POSES - 1)


def place(i):
    """capture_orbit.place: pose i of the orbit."""
    a = a0 + step * i
    cam.position = float3(cx + radius * math.cos(a), height, cz + radius * math.sin(a))
    cam.target = float3(cx, cy, cz)


os.makedirs(OUT_DIR, exist_ok=True)
m.frameCapture.outputDir = OUT_DIR
m.frameCapture.baseFilename = TAG
place(FIRST)
m.renderFrame()  # the camera settles
f0 = int(m.clock.frame) + 1  # the frame the next renderFrame() draws
poses = {}
for k in range(COUNT):
    poses[f0 + k * PER_POSE + PER_POSE - 1] = FIRST + k
m.frameCapture.addFrames(g, sorted(poses))
with open(os.path.join(OUT_DIR, "%s.poses.json" % TAG), "w") as fh:
    json.dump({"scene": NAME, "display": [W, H], "per_pose": PER_POSE, "spp": params["mBaselineSamplePerPixel"],
               "orbit_deg": DEGREES, "center": CENTER, "poses": POSES,
               "frames": {str(f): i for f, i in sorted(poses.items())}}, fh, indent=1)
print("[orbit_reference] %s %dx%d poses %d..%d x %d frames x %d spp -> %s"
      % (NAME, W, H, FIRST, FIRST + COUNT - 1, PER_POSE, params["mBaselineSamplePerPixel"], OUT_DIR))
sys.stdout.flush()
bad = 0
for k in range(COUNT):
    place(FIRST + k)
    for j in range(PER_POSE):
        if int(m.clock.frame) + 1 != f0 + k * PER_POSE + j:
            bad += 1
        m.renderFrame()
    if k % 20 == 0:
        print("[orbit_reference] pose %d" % (FIRST + k))
        sys.stdout.flush()
for _ in range(4):
    m.renderFrame()  # let the last capture land
if bad:
    print("[orbit_reference] CLOCK STALL: %d frames off the schedule; discard this run" % bad)
    with open(os.path.join(OUT_DIR, "%s.CLOCK_STALL.txt" % TAG), "w") as fh:
        fh.write("%d frames off the schedule\n" % bad)
print("[orbit_reference] done")
sys.stdout.flush()
exit()
