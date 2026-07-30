---
name: Ephemeral Gastronomy
colors:
  surface: '#0d141d'
  surface-dim: '#0d141d'
  surface-bright: '#333a44'
  surface-container-lowest: '#080f17'
  surface-container-low: '#151c25'
  surface-container: '#192029'
  surface-container-high: '#232a34'
  surface-container-highest: '#2e353f'
  on-surface: '#dce3f0'
  on-surface-variant: '#e4bebc'
  inverse-surface: '#dce3f0'
  inverse-on-surface: '#2a313b'
  outline: '#ab8987'
  outline-variant: '#5b403f'
  surface-tint: '#ffb3b1'
  primary: '#ffb3b1'
  on-primary: '#680011'
  primary-container: '#ff535a'
  on-primary-container: '#5b000e'
  inverse-primary: '#bb162c'
  secondary: '#ffdb9d'
  on-secondary: '#412d00'
  secondary-container: '#feb700'
  on-secondary-container: '#6b4b00'
  tertiary: '#4edea3'
  on-tertiary: '#003824'
  tertiary-container: '#00a572'
  on-tertiary-container: '#00311f'
  error: '#ffb4ab'
  on-error: '#690005'
  error-container: '#93000a'
  on-error-container: '#ffdad6'
  primary-fixed: '#ffdad8'
  primary-fixed-dim: '#ffb3b1'
  on-primary-fixed: '#410007'
  on-primary-fixed-variant: '#92001c'
  secondary-fixed: '#ffdea8'
  secondary-fixed-dim: '#ffba20'
  on-secondary-fixed: '#271900'
  on-secondary-fixed-variant: '#5e4200'
  tertiary-fixed: '#6ffbbe'
  tertiary-fixed-dim: '#4edea3'
  on-tertiary-fixed: '#002113'
  on-tertiary-fixed-variant: '#005236'
  background: '#0d141d'
  on-background: '#dce3f0'
  surface-variant: '#2e353f'
typography:
  display-lg:
    fontFamily: Playfair Display
    fontSize: 64px
    fontWeight: '700'
    lineHeight: 72px
    letterSpacing: -0.02em
  headline-lg:
    fontFamily: Playfair Display
    fontSize: 48px
    fontWeight: '700'
    lineHeight: 56px
  headline-lg-mobile:
    fontFamily: Playfair Display
    fontSize: 32px
    fontWeight: '700'
    lineHeight: 40px
  headline-md:
    fontFamily: Playfair Display
    fontSize: 32px
    fontWeight: '600'
    lineHeight: 40px
  body-lg:
    fontFamily: Inter
    fontSize: 18px
    fontWeight: '400'
    lineHeight: 28px
  body-md:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 24px
  label-md:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '600'
    lineHeight: 20px
    letterSpacing: 0.05em
  label-sm:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: '500'
    lineHeight: 16px
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  container-max: 1440px
  columns: '12'
  gutter: 24px
  margin-desktop: 80px
  margin-mobile: 20px
  unit-xs: 4px
  unit-sm: 8px
  unit-md: 16px
  unit-lg: 32px
  unit-xl: 64px
---

## Brand & Style
The design system embodies a premium, "Midnight Lounge" aesthetic tailored for high-end food technology. It blends the elegance of fine dining with the precision of modern AI. The visual language is defined by **Glassmorphism**, utilizing deep layers of translucency and light refraction to create a sense of physical depth. 

The emotional response should be one of curated exclusivity—calm, sophisticated, and appetizing. High-contrast typography paired with soft background blurs ensures that while the interface feels atmospheric, the content remains the focal point.

## Colors
The palette is rooted in deep, cinematic shadows to allow vibrant food photography and accent colors to "pop." 

- **Primary Red (#E23744):** Used for critical actions, branding, and active indicators.
- **Warm Gold (#FFB800):** Reserved for excellence—ratings, premium tiers, and badges.
- **Glass Surfaces:** Surfaces are not solid colors but layers of semi-transparent white over the charcoal background, creating a frosted effect.
- **Status Colors:** Success and Error tokens are high-chroma to ensure visibility against the dark backdrop.

## Typography
The typographic scale relies on a high-contrast pairing between a sophisticated serif and a utilitarian sans-serif.

- **Headlines:** Use Playfair Display for all major headings and editorial moments. This introduces a "menu-style" sophistication.
- **UI & Body:** Use Inter for all functional elements, descriptions, and data. It provides the necessary clarity against complex glass backgrounds.
- **Hierarchy:** Use larger font weights for titles to anchor the user's eye, and muted gray (#9CA3AF) for secondary body text to maintain visual balance.

## Layout & Spacing
This design system utilizes a **Fixed Grid** model for desktop to maintain the integrity of large-scale glass cards and editorial layouts.

- **Desktop (1440px):** A 12-column grid with 24px gutters. Use generous 80px side margins to create an "airy" boutique feel.
- **Mobile:** Transition to a fluid single-column layout with 20px margins.
- **Rhythm:** Spacing follows a 4px/8px baseline. Use `unit-lg` (32px) for section padding and `unit-xl` (64px) for vertical separation between major layout blocks.

## Elevation & Depth
Depth is expressed through **Backdrop Refraction** rather than traditional black shadows.

1.  **Level 0 (Base):** Deep Charcoal gradient.
2.  **Level 1 (Cards/Panels):** `rgba(255, 255, 255, 0.04)` fill with `12px` backdrop-blur. 1px border `rgba(255, 255, 255, 0.08)`.
3.  **Level 2 (Floating/Modals):** `rgba(255, 255, 255, 0.08)` fill with `24px` backdrop-blur. Add a subtle Primary Red (#E23744) outer glow with 20% opacity for focused items.

Avoid opaque backgrounds. Every layer should allow a hint of the underlying color to bleed through, maintaining the "glass" narrative.

## Shapes
The shape language is modern and approachable. 
- **Standard Cards:** 16px (`rounded-lg`) corner radius to create a soft, premium feel.
- **Badges/Chips:** Always pill-shaped (full radius) to contrast against the structured grid.
- **Buttons:** 12px radius for a balanced, tactile appearance that isn't too sharp or too playful.

## Components
- **Buttons:** Primary buttons are Solid Red (#E23744) with white text. Apply a subtle drop shadow of the same color (spread: 2px, blur: 12px, opacity: 0.3) to simulate a soft glow.
- **Glass Cards:** Must include the 1px internal border (`border_glass`) to define the edges against the dark background.
- **Star Ratings:** Use the Gold (#FFB800) accent. Stars should have a slight outer glow when rated 5/5.
- **Segmented Controls:** Background should be a darker glass variant. The active segment is Primary Red with a 1px white inset border for crispness.
- **Input Fields:** Semi-transparent base with a 1px border that turns Red on focus. Placeholder text uses Text Secondary (#9CA3AF).
- **Sticky Side Panels:** Use the highest blur value (20px+) to ensure legibility of content scrolling underneath.
- **Pill Badges:** Used for cuisines. Use a thin red border for "Recommended" and a neutral gray border for others.