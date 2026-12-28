"""Probe the initial viewport for paint hidden by overlays, including pointer-events:none."""
from base64 import b64encode


CLIPPED = r"""css => (
    css.clipPath.startsWith('inset(') && /^inset\([\d.]+%\)$/.test(css.clipPath) &&
    parseFloat(css.clipPath.slice(6)) >= 50
) || (
    ['absolute', 'fixed'].includes(css.position) &&
    /^rect\((0px|1px), \1, \1, \1\)$/.test(css.clip)
)"""


# Hit testing cannot see through an opaque decoration with pointer-events:none.
# A temporary CSS highlight changes paint but neither text nor box geometry.
# Check only fully on-screen text. Keep scrolling, form state and original PNGs intact.
_HIGHLIGHT = r"""
eligible => {
    if (!window.CSS?.highlights || !document.body) return null;
    const overlay = css => ['absolute','fixed','sticky'].includes(css.position);
    const nodes = document.querySelectorAll('body,body *');
    if (![...nodes].some(el => overlay(getComputedStyle(el)) ||
        ['::before','::after'].some(ps => {
            const css = getComputedStyle(el, ps);
            return css.content !== 'none' && overlay(css);
        }))) return null;

    const clipped = """ + CLIPPED + r""";
    function hiddenHint(parent) {
        for (let p = parent; p; p = p.parentElement) {
            if (clipped(getComputedStyle(p))) return true;
        }
        return false;
    }
    const ranges = [], boxes = [];
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let node; node = walker.nextNode();) {
        const parent = node.parentElement;
        const el = parent.closest('[data-testid]');
        if (!el || !node.data.trim() || parent instanceof SVGElement ||
            typeof eligible[el.dataset.testid] !== 'string' ||
            !eligible[el.dataset.testid].includes(node.data.trim()) ||
            !parent.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}) || hiddenHint(parent)) continue;
        const range = document.createRange();
        range.selectNodeContents(node);
        if (!range.getClientRects().length) continue;
        ranges.push(range);
        const glyph = document.createRange();
        for (const part of node.data.matchAll(/[\u4e00-\u9fff]|\d+/g)) {
            glyph.setStart(node, part.index);
            glyph.setEnd(node, part.index + part[0].length);
            const r = glyph.getBoundingClientRect();
            if (r.width < 5 || r.height < 6 || r.left < 0 || r.top < 0 ||
                r.right > innerWidth || r.bottom > innerHeight) continue;
            boxes.push([el.dataset.testid, r.x, r.y, r.width, r.height]);
            if (boxes.length >= 1024) break;
        }
        if (boxes.length >= 1024) break;
    }
    if (!boxes.length) return null;
    let key = 'probe';
    while (CSS.highlights.has(key)) key += 'x';
    const sheet = new CSSStyleSheet();
    document.adoptedStyleSheets.push(sheet);
    CSS.highlights.set(key, new Highlight(...ranges));
    return {
        paint(color) {
            sheet.replaceSync('::highlight('+key+') {color:'+color+'; background-color:'+color+'}');
        },
        clear() {
            CSS.highlights.delete(key);
            document.adoptedStyleSheets = document.adoptedStyleSheets.filter(s => s !== sheet);
        },
        async compare(shots) {
            const canvas = new OffscreenCanvas(innerWidth,innerHeight);
            const context = canvas.getContext('2d', {willReadFrequently:true});
            for (const encoded of shots) {
                const bytes = Uint8Array.from(atob(encoded), c => c.charCodeAt(0));
                const image = await createImageBitmap(new Blob([bytes],{type:'image/png'}));
                context.drawImage(image, 0, 0);
                context.globalCompositeOperation = 'difference';
                image.close();
            }
            const hidden = new Set();
            for (const [id,x,y,w,h] of boxes) {
                const pixels = context.getImageData(x+1,y+1,w-2,h-2).data;
                if (!pixels.some((c,i) => i % 4 !== 3 && c > 2)) hidden.add(id);
            }
            return [...hidden];
        }
    };
}
"""


def covered_labels(page, elements):
    text = {key: item["raw"] for key, item in elements.items() if item.get("raw") and item.get("fits")}
    if not text:
        return []
    probe = page.evaluate_handle(_HIGHLIGHT, text)
    try:
        if not probe.evaluate("probe => Boolean(probe)"):
            return []
        images = []
        try:
            for color in ("black", "white"):
                probe.evaluate("(probe, color) => probe.paint(color)", color)
                images.append(b64encode(page.screenshot(timeout=5000)).decode("ascii"))
        finally:
            probe.evaluate("probe => probe.clear()")
        return probe.evaluate("(probe, images) => probe.compare(images)", images)
    finally:
        probe.dispose()
