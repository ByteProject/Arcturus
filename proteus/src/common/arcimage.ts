/*

Proteus arc_image band
======================

The picture band of the arc_image extension (docs/08 in the Arcturus
repository): a picture across the top of the screen, above the text
area. The Blorb carries the master PNGs as Pict resources and declares
itself with an ARCI chunk; the game draws by id through EXT:0x80, which
the patched ZVM forwards here. Id 0 clears the band. An id that cannot
be resolved is ignored silently and play continues.

The band lives OUTSIDE the gameport and pushes it down through the
--arc-band-height variable: GlkOte's own ResizeObserver on the gameport
then re-measures and lays the windows out in the remaining space, so
the input line stays on screen however tall the picture is.

Copyright (c) 2026 Stefan Vogt (part of the Arcturus project)
MIT licenced

*/

import type {Blorb} from '../upstream/asyncglk/src/index-browser.js'

export type ArcImageDraw = (id: number, mode: number) => void

/** Mode 0 (docs/08 point 2a): the lines of text that always stay visible
 * below the status line, whatever the picture's shape. */
const TEXT_LINES = 8

/** The size a mode 0 picture is shown at: in its own proportions, enlarged
 * in whole steps only (pixel art stays crisp), shrunk as a whole when it
 * does not fit. Undefined when there is no room for it. */
export function free_size(iw: number, ih: number, max_w: number, max_h: number): [number, number] | undefined {
    if (Math.min(iw, ih, max_w, max_h) < 1) {
        return undefined
    }
    const whole = Math.floor(Math.min(max_w / iw, max_h / ih))
    const scale = whole >= 1 ? whole : Math.min(max_w / iw, max_h / ih)
    return [Math.max(1, Math.floor(iw * scale)), Math.max(1, Math.floor(ih * scale))]
}

/** The tallest a mode 0 picture may be: two thirds of the page, and never so
 * tall that the status line and the lines of text below it go short. */
function height_limit(): number {
    const page = document.body.clientHeight
    const buffer = document.querySelector('.BufferWindow')
    let line = 24
    let padding = 0
    if (buffer) {
        const style = getComputedStyle(buffer)
        line = parseFloat(style.lineHeight) || parseFloat(style.fontSize) * 1.5 || line
        padding = (parseFloat(style.paddingTop) || 0) + (parseFloat(style.paddingBottom) || 0)
    }
    const grid = document.querySelector('.GridWindow')
    const status = Math.max(line, grid ? grid.getBoundingClientRect().height : 0)
    const limit = Math.min(page * 2 / 3, page - status - padding - TEXT_LINES * line)
    return limit >= line ? limit : 0
}

/** When the Blorb declares arc_image pictures (the ARCI chunk), build
 * the band above the gameport and return the draw handler the engine
 * forwards EXT:0x80 to. Returns undefined otherwise, in which case the
 * capability bit is left alone and the game never draws. */
export function setup_arc_image(blorb?: Blorb): ArcImageDraw | undefined {
    if (!blorb) {
        return undefined
    }
    const arci = blorb.chunks.find(chunk => chunk.chunktype === 'ARCI')
    if (!arci) {
        return undefined
    }

    const gameport = document.getElementById('gameport')
    if (!gameport || !gameport.parentElement) {
        return undefined
    }
    const band = document.createElement('div')
    band.id = 'arc-image-band'
    band.style.display = 'none'
    const img = document.createElement('img')
    img.alt = ''
    band.appendChild(img)
    gameport.parentElement.insertBefore(band, gameport)

    // The flex layout (parchment.css) reflows the gameport whenever the
    // band changes, and GlkOte re-measures on its own. The one thing
    // GlkOte's relayout does not promise is the buffer window's scroll
    // position, so pin the transcript back to the prompt after each band
    // change: once when the band size settles, once after the relayout.
    const scroll_to_prompt = () => {
        for (const el of document.querySelectorAll('.BufferWindow')) {
            el.scrollTop = el.scrollHeight
        }
    }
    const settle = () => {
        requestAnimationFrame(scroll_to_prompt)
        setTimeout(scroll_to_prompt, 120)
        setTimeout(scroll_to_prompt, 400)
    }
    // Mode 0 takes the size from the picture, so it is known only once the
    // picture has loaded, and it follows the page through every resize. Modes
    // 9 and 12 stay with the stylesheet: the width of the page, as always.
    let free = false
    const fit = () => {
        if (!free || !img.naturalWidth) {
            return
        }
        const width = Math.min(document.body.clientWidth, parseFloat(getComputedStyle(band).maxWidth) || Infinity)
        const size = free_size(img.naturalWidth, img.naturalHeight, width, height_limit())
        band.style.display = size ? '' : 'none'
        if (size) {
            img.style.width = `${size[0]}px`
            img.style.height = `${size[1]}px`
            img.style.imageRendering = size[0] < img.naturalWidth ? 'auto' : ''
        }
    }
    img.addEventListener('load', () => {
        fit()
        settle()
    })
    window.addEventListener('resize', fit)
    if (window.ResizeObserver) {
        new ResizeObserver(settle).observe(band)
    }

    return (id: number, mode: number) => {
        if (id === 0) {
            free = false
            band.style.display = 'none'
            img.removeAttribute('src')
            settle()
            return
        }
        const url = blorb.get_image_url(id)
        if (url) {
            free = mode === 0
            band.classList.toggle('free', free)
            if (!free) {
                img.removeAttribute('style')
            }
            // A mode 0 picture shows once its size is known (fit, on load);
            // until then the page keeps its layout.
            band.style.display = free ? 'none' : ''
            img.src = url
            if (free && img.complete) {
                fit()
            }
            settle()
        }
    }
}
