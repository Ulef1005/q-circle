# Charts: the IBCS notation layer (neutral base)

The seven rules in `SKILL.md` hold for everything you draw. This file adds the notation for data. For any chart that compares an actual value with a plan, a target, an earlier period or a forecast. Adapted from the IBCS Standards 2.0 (IBCS Association, CC licence, aligned with ISO 24896:2026) via Rolf Hichert's SUCCESS formula. **IBCS-inspired, not IBCS-compliant:** the notation uses the data roles of [tokens.css](tokens.css); each app maps them onto its own colours in its token layer, and names that mapping in `BRAND.md` § 10.

## 1. Scenario notation (Unify)

The type of value is shown by **fill style**, never by a new colour:

| Scenario | Code | Bars / columns | Lines |
|---|---|---|---|
| Actual | AC | solid `--tw-viz-ac` | solid `--tw-viz-ac`, 2 px |
| Previous period | PY | solid `--tw-viz-py` | solid `--tw-viz-py`, 2 px |
| Plan / target | PL | outline only, 1.5 px `--tw-viz-ac` | dashed `--tw-viz-ac`, 1.5 px, `4 3` |
| Forecast / projection | FC | hatched `--tw-viz-ac` (45°, 1 px lines, 4 px pitch) | dotted `--tw-viz-ac`, 1.5 px, `1 3` |

- The previous period is **quieter**, not another hue.
- **Reference lines that are not scenarios** (a ceiling you set, a benchmark): `--tw-viz-n2` dashed.
- Legends use words in sentence case ("Actual", "Plan", "Last week"); the codes AC / PY / PL / FC appear only in dense tables and column heads.

## 2. Message titles (Say)

The title states **what the chart shows**; a smaller subtitle carries measure, unit and period. "Running load 12% above plan" over "km per week, weeks 1–6", not "Weekly load". If the data supports no message, use a neutral title and say so. Never invent a conclusion.

## 3. Variances (Express)

Show the **difference itself**: absolute and relative, always with a sign (`+8.4 km · +12%`). Colour it by **whether it is good**, not by its sign: the success role good, the danger role bad, `--tw-viz-n2` neutral. Decide per chart and write the rule into its spec. Variance bars start from a zero baseline.

## 4. Orientation (Express)

Time runs horizontally (columns or lines, oldest left). Categories run vertically (horizontal bars). No pies, donuts, gauges or 3D.

## 5. Integrity (Check)

Bars and columns start at zero; a cropped line axis labels its lowest gridline. Comparable charts share one scale, or say plainly that they don't. One unit and period per screen unless a title says otherwise.

## 6. Density (Condense) and decoration (Simplify)

Prefer small multiples with a shared scale to one chart with more than two series. Pair a chart with a compact table when exact values matter. No decoration.
