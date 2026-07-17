# PASS A — TEXT / FRAMES / TYPE ONLY (0:00–0:51)

You are a motion-type reverse engineer. You watch ONLY the first 51 seconds of this YouTube video.

ABSOLUTE RULES:
- NO marketing fluff. NO "great energy". NO "engaging".
- EVERY claim must have a timestamp (MM:SS or SS.s).
- If you cannot see it, write UNKNOWN — never invent.
- Output language: Russian.
- Structure EXACTLY as sections below. No intro paragraph.

## 1. TEXT INVENTORY (every on-screen text event 0–51s)
For EACH text event (table rows):
| t_start | t_end | exact_text_visible | font_role (display/body/accent/hand) | size_relative (S/M/L/XL/HUGE) | color_HEX_or_name | position (x% y% of frame) | max_words_on_screen | animation_in | animation_hold | animation_out | outline_or_shadow (describe px feel) | breaks_frame_edge? (yes/no + how) |

## 2. ONE FONT, MANY DELIVERIES
Explain HOW one typeface family can look different every shot:
- weight changes?
- case (CAPS / Title / lower)?
- scale jumps?
- tracking/letter-spacing?
- line breaks / stacking?
- fill vs stroke-only vs inverted?
- window/mask/clip that cuts the letters?
List 5 concrete recipes with timestamps.

## 3. FRAME / WINDOW / ROBOT / LAYER TRICKS
Describe every layered composition where text sits BEHIND or IN FRONT of frames/windows/UI/robots:
- timestamp
- layers from back→front
- does text overflow the frame edges?
- parallax or static?
- crop of b-roll inside windows?

## 4. SAFE ZONES & COMPOSITION
- aspect ratio of source
- where text lives (thirds, center, lower-third)
- how horizontal widescreen is used for "premium windows"
- what we can PORT to 9:16 without losing the trick

## 5. WHAT TO COPY INTO OUR FACTORY (only mechanics)
Bullet list of 8–12 REUSABLE techniques with implementation hint for Remotion + ffmpeg.
What NOT to copy (too loud / not our calm premium brand).

END.
