// Click-to-zoom for the documentation images (no dependencies, no build step).
// Loaded from the VitePress `head`; turns every image inside the page content into a button that
// opens the image full size in an overlay. Click or Esc closes it; Enter/Space opens it.
(function () {
    'use strict';

    var overlay = null;

    function close() {
        if (!overlay) return;
        overlay.remove();
        overlay = null;
        document.removeEventListener('keydown', onKey);
        document.documentElement.style.overflow = '';
    }

    function onKey(event) {
        if (event.key === 'Escape') {
            close();
            return;
        }
        if (overlay && event.target === document.activeElement && event.target.tagName === 'IMG') {
            if (event.key === 'Enter' || event.key === ' ') {
                event.preventDefault();
                open(event.target);
            }
        }
    }

    function open(img) {
        close();
        overlay = document.createElement('div');
        overlay.setAttribute('role', 'dialog');
        overlay.setAttribute('aria-label', img.alt || 'Image');
        overlay.style.cssText = [
            'position:fixed', 'inset:0', 'z-index:2147483000', 'display:flex',
            'align-items:center', 'justify-content:center', 'padding:3vmin',
            'background:rgba(8,10,16,.92)', 'cursor:zoom-out', 'overflow:auto'
        ].join(';');
        var big = document.createElement('img');
        big.src = img.currentSrc || img.src;
        big.alt = img.alt || '';
        big.style.cssText = 'max-width:100%;max-height:100%;box-shadow:0 20px 60px rgba(0,0,0,.5);background:#fff';
        overlay.appendChild(big);
        overlay.addEventListener('click', close);
        document.addEventListener('keydown', onKey);
        document.body.appendChild(overlay);
        document.documentElement.style.overflow = 'hidden';
    }

    function decorate() {
        var images = document.querySelectorAll('.vp-doc img:not([data-zoomable])');
        for (var i = 0; i < images.length; i++) {
            var img = images[i];
            img.setAttribute('data-zoomable', '');
            img.setAttribute('tabindex', '0');
            img.setAttribute('role', 'button');
            img.setAttribute('aria-label', (img.alt || 'Image') + ' - open full size');
            img.style.cursor = 'zoom-in';
            img.addEventListener('click', function (event) {
                event.preventDefault();
                open(event.currentTarget);
            });
        }
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', decorate);
    else decorate();
    // VitePress swaps page content client-side.
    window.addEventListener('load', decorate);
    new MutationObserver(decorate).observe(document.documentElement, { childList: true, subtree: true });
})();
