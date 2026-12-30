---
name: "The Beacon — RESCUE360"
description: "Calm, high-contrast night-navy emergency response design system built around a glowing three-ring SOS beacon."
---

## Overview

**The Beacon** is the design system for **RESCUE360** (*"Every Second Matters. Every Life Counts."*), an intelligent emergency response platform for Android mobile and web administration. Under acute stress, every pixel must reduce cognitive load: generous negative space, one dominant focal point per screen, high-contrast legibility, and 48dp minimum touch targets positioned for one-handed reach.

The visual style pairs **Calm High-Contrast Utility** with **Tonal Layering**. Deep night-navy surfaces keep light typography crisp without halation, while Rescue Red is strictly reserved for active emergencies and the signature three-ring SOS beacon.

## Colors

The palette is anchored in deep night-navy surfaces that step upward in brightness to establish hierarchy without heavy drop shadows.

- **Night Navy (`#07142B`):** Primary canvas background.
- **Raised Surface (`#10233F`):** Primary cards, status tiles, and resting controls.
- **Elevated Sheet (`#19325A`):** Bottom sheets, active overlays, and high-priority panels.
- **Beacon White (`#F7F9FC`):** Primary text and critical readouts.
- **Mist (`#AFC0D9`):** Secondary labels, timestamps, and metadata.
- **Rescue Red (`#FF3B47`):** Reserved strictly for SOS triggers, active emergency beacons, and urgent 112 actions. Never used decoratively.
- **Safe Teal (`#27D3B5`):** Verified responder arrival, resolved states, and active GPS lock.
- **Warning Amber (`#FFB547`):** Degraded connectivity, pending verification, and caution states.

```yaml
colors:
  night-navy: "#07142B"
  raised-surface: "#10233F"
  elevated-sheet: "#19325A"
  beacon-white: "#F7F9FC"
  mist: "#AFC0D9"
  rescue-red: "#FF3B47"
  on-rescue-red: "#07142B"
  rescue-red-tint: "#2E1428"
  safe-teal: "#27D3B5"
  on-safe-teal: "#07142B"
  safe-teal-tint: "#0D2F3B"
  warning-amber: "#FFB547"
  on-warning-amber: "#07142B"
  warning-amber-tint: "#2C261F"
  surface: "#07142B"
  on-surface: "#F7F9FC"
  surface-container: "#10233F"
  surface-container-high: "#19325A"
  on-surface-variant: "#AFC0D9"
  primary: "#27D3B5"
  on-primary: "#07142B"
  secondary: "#19325A"
  on-secondary: "#F7F9FC"
  error: "#FF3B47"
  on-error: "#07142B"
  success: "#27D3B5"
  on-success: "#07142B"
  warning: "#FFB547"
  on-warning: "#07142B"
  outline: "#2B4670"
  outline-variant: "#1B3154"
```

## Typography

A two-font pairing engineered for instant scanning under pressure: **Barlow Semi Condensed** (Bold) delivers compact, high-impact headings and large countdown timers, while **Atkinson Hyperlegible** ensures every body line, coordinate, and medical instruction remains unmistakable at a glance.

```yaml
typography:
  display-lg:
    fontFamily: "Barlow Semi Condensed"
    fontSize: 44px
    fontWeight: 700
    lineHeight: 48px
    letterSpacing: -0.5px
  display-lg-mobile:
    fontFamily: "Barlow Semi Condensed"
    fontSize: 32px
    fontWeight: 700
    lineHeight: 36px
    letterSpacing: -0.25px
  headline-lg:
    fontFamily: "Barlow Semi Condensed"
    fontSize: 36px
    fontWeight: 700
    lineHeight: 42px
    letterSpacing: -0.25px
  headline-lg-mobile:
    fontFamily: "Barlow Semi Condensed"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: 0px
  headline-md:
    fontFamily: "Barlow Semi Condensed"
    fontSize: 24px
    fontWeight: 700
    lineHeight: 30px
    letterSpacing: 0px
  title-lg:
    fontFamily: "Barlow Semi Condensed"
    fontSize: 20px
    fontWeight: 600
    lineHeight: 26px
    letterSpacing: 0.1px
  body-lg:
    fontFamily: "Atkinson Hyperlegible"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0.15px
  body-md:
    fontFamily: "Atkinson Hyperlegible"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 22px
    letterSpacing: 0.15px
  body-sm:
    fontFamily: "Atkinson Hyperlegible"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0.2px
  label-lg:
    fontFamily: "Atkinson Hyperlegible"
    fontSize: 15px
    fontWeight: 700
    lineHeight: 20px
    letterSpacing: 0.25px
  label-md:
    fontFamily: "Atkinson Hyperlegible"
    fontSize: 13px
    fontWeight: 700
    lineHeight: 18px
    letterSpacing: 0.25px
  label-sm:
    fontFamily: "Atkinson Hyperlegible"
    fontSize: 12px
    fontWeight: 700
    lineHeight: 16px
    letterSpacing: 0.4px
```

## Layout & Spacing

Android mobile screens follow a **Fluid Single-Column Grid** (`390px` reference width) with generous `20px` horizontal page margins and `48dp` (`48px`) minimum touch targets. Primary actions—especially the SOS Beacon and Call 112 bar—sit within the lower two-thirds thumb zone for effortless one-handed operation. Desktop admin views use a **12-Column Fluid Grid** with `24px` gutters.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 12px
  gutter-lg: 16px
  gutter-xl: 24px
  section: 32px
  page-margin: 20px
```

## Elevation & Depth

Depth is communicated strictly through **tonal surface stepping** rather than heavy drop shadows: Night Navy (`#07142B`) sits at the base, Raised Surface (`#10233F`) lifts interactive cards and selectors, and Elevated Sheet (`#19325A`) brings active bottom sheets and confirmation panels forward. Hairline `1px` borders in `outline-variant` (`#1B3154`) or `outline` (`#2B4670`) are used sparingly to separate overlapping map sheets.

## Shapes

Generous, approachable rounding softens urgent interfaces while keeping geometry crisp. Interactive pills and the signature SOS beacon use full circular radii; cards and bottom sheets step down cleanly so nested elements remain concentric.

```yaml
rounded:
  sm: 8px
  DEFAULT: 12px
  md: 16px
  lg: 20px
  xl: 28px
  full: 9999px
```

## Motion & Micro-interaction

Motion is strictly purposeful: it animates only for **SOS press-and-hold**, **sending pulse**, **responder movement**, and **status transitions**. Nothing loops decoratively in idle states, and all animations honor `prefers-reduced-motion` using `transform` and `opacity` only.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  beacon-hold:
    duration: 1800ms
    delay: 0ms
    timingFunction: linear
  beacon-pulse:
    duration: 1600ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  sheet-enter:
    duration: 260ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
```

## Voice & Content Strategy

- **Tone:** Calm, precise, and direct. Never alarmist, never chatty.
- **Capitalisation:** Sentence case for headings, labels, and status messages; uppercase only for the `SOS` and `CALL 112` emergency identifiers.
- **Action Labels:** Verb-first outcomes (`Call 112`, `Hold 2s for SOS`, `Notify family`, `Cancel alert`).
- **Numbers & Coordinates:** Always tabular (`tabular-nums`) for ETAs, countdowns, GPS accuracy (`±4m`), and timestamps.
- **Failure & Offline States:** State clearly what happened and offer an immediate fallback (`Offline — Call 112 directly or retry SOS`).

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Typography** → `@components/typography.html` — `typography-display`, `typography-body`, `typography-label`
