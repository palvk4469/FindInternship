'use client'

// The WebGL glass (engine.ts, dom-snapshot.ts: about 200 KB) loads after the page is up, so it
// never delays the first paint. Until it arrives each host keeps its own CSS look, exactly as it
// does before the first glass frame or without WebGL (see glass-layer.tsx).
import dynamic from 'next/dynamic'

export const GlassLayer = dynamic(() => import('./glass-layer').then((m) => m.GlassLayer), {
  ssr: false,
})

export const GlassLens = dynamic(() => import('./glass-lens').then((m) => m.GlassLens), {
  ssr: false,
})
