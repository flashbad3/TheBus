# TheBus — Minimal UI / UX

## Principles

Ultra fast, easy, minimal. Large taps (bus motion). One job per screen.

## Bottom navigation

1. Home  
2. My Tickets (Current | Past)  
3. Account  

## Phase 1 screens

| Screen | Content |
|--------|---------|
| Home | Tap NFC / Enter bus code |
| Stops | Next stops + fare |
| Confirm | From → To, ₹, Pay |
| Issuing | “Getting your ticket…” |
| Ticket | QR, time, from/to, amount, legs (1) |
| My Tickets | Current / Past cards |

No map on NFC path.

## Phase 2 additions

| Screen | Content |
|--------|---------|
| Plan | Google map, from/to, BUS+WALK legs, cumulative ₹ |
| Ticket | Same QR + **all legs** listed |
| Web | Same flows; lazy-load map |

## Current vs Past

- **Current:** ISSUED and valid  
- **Past:** USED / EXPIRED / validity passed  
