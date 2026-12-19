/* The server's image URLs serve the full-size JPEG as they are; size= picks a thumbnail or the PNG. */

// Longest edge of the small thumbnail, THUMB_EDGES in app/images/jpgs.py
const SMALL_EDGE_PX = 384

export const sized = (url, size) => `${url}${url.includes('?') ? '&' : '?'}size=${size}`

/** The smaller thumbnail that still covers a tile this many CSS px wide on this screen. */
export const thumbUrl = (url, cssPx) =>
  sized(url, cssPx * (window.devicePixelRatio || 1) <= SMALL_EDGE_PX ? 'small' : 'medium')
