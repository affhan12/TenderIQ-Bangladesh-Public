/**
 * Chart colours. Categorical slots are used in this fixed order (never cycled or re-sorted by rank);
 * the order was checked for colour-blind separation (adjacent ΔE ≥ 8) and normal-vision separation.
 * Slots 3, 5 and 6 are below 3:1 contrast on white, so every chart that uses them prints values or a legend.
 */
export const SERIES = ["#059669", "#3d7fe0", "#f47230", "#8b5cf6", "#f2a600", "#ee7fac", "#008a17", "#ec4647"] as const;

/** Neutral for "other", "unclassified" or "no data" segments. */
export const NEUTRAL = "#c3cdb9";

/** Reserved status colours; always shown together with a text label. */
export const STATUS = { good: "#0aac23", warning: "#fbb315", serious: "#f18a59", critical: "#dc3c3d" } as const;

/** Chart chrome. */
export const GRID = "#e7ebe3";
export const AXIS = "#c3cdb9";

export const seriesColor = (i: number) => (i < SERIES.length ? SERIES[i] : NEUTRAL);
