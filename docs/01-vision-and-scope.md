# TheBus — Vision and Scope

## Problem

Bus conductors take too long to issue paper tickets. Almost every rider has a smartphone. TheBus lets riders book a digital ticket on the phone in seconds.

## Principles (non-negotiable)

1. Ultra fast — after payment success, ticket on screen in under 2 seconds  
2. Easy and minimal UI  
3. Configurable bus codes, stops, destination fares (CSV → DB)  
4. Phase 1 entities must expand into Phase 2 without rewrite  

## In scope

### Phase 1 (5–7 days)

- NFC tap or enter bus code  
- GPS boarding stop + next stops + fare  
- Razorpay pay → one ticket (QR, time, from, to)  
- My Tickets: Current | Past  
- Journey schema with **one BUS leg** (ready for multi-leg later)  

### Phase 2 (10–15 days)

- Source + destination on **TheBus map**  
- Google Routes TRANSIT for which buses + walk between stands  
- TheBus DB for exact fares  
- **One cumulative amount**, **one ticket** listing all legs  
- Website (PWA) same APIs and UX  

## Out of scope (for now)

- Pay button inside Google Maps consumer app  
- Live BMTC operator integration / legal fare collection (demo + Razorpay test first)  
- iOS (Android + web first)  
- Conductor hardware POS (Phase 3)  

## Market

India — Bengaluru (BMTC-style city buses). Seed data for a few demo routes.
