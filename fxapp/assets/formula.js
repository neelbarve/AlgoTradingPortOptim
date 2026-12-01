/* ƒx buttons (components.formula): each opens a small overlay with the formula behind a metric.
   One is open at a time. It sits under its button, or above it when there's no room below, stays inside the
   window, follows the page as it scrolls, and closes on a second click, a click outside, Escape, or a resize.
   It is placed against the window (position: fixed), so a table box that scrolls sideways can't clip it. */
(function () {
    "use strict";
    var open = null;  // {button, pop}
    var watch = window.ResizeObserver ? new ResizeObserver(function () { if (open) { place(); } }) : null;

    function place() {
        if (!open.button.isConnected) { close(false); return; }
        var b = open.button.getBoundingClientRect(), pop = open.pop, margin = 8, gap = 6;
        var w = pop.offsetWidth, h = pop.offsetHeight;
        var left = Math.min(b.left, window.innerWidth - w - margin);
        var top = b.bottom + gap;
        if (top + h > window.innerHeight - margin) {  // no room below: above the button, else as low as still fits
            var above = b.top - gap - h;
            top = above >= margin ? above : window.innerHeight - margin - h;
        }
        pop.style.left = Math.max(margin, left) + "px";
        pop.style.top = Math.max(margin, top) + "px";
    }

    function close(refocus) {
        if (!open) { return; }
        var button = open.button;
        open.pop.classList.remove("open");
        button.setAttribute("aria-expanded", "false");
        if (watch) { watch.disconnect(); }
        open = null;
        if (refocus && button.isConnected) { button.focus(); }
    }

    function show(button) {
        var pop = document.getElementById(button.getAttribute("aria-controls"));
        if (!pop) { return; }
        pop.classList.add("open");
        button.setAttribute("aria-expanded", "true");
        open = {button: button, pop: pop};
        place();
        if (watch) { watch.observe(pop); }  // MathJax draws after opening on a first view; re-place when it grows
    }

    document.addEventListener("click", function (e) {
        var button = e.target.closest && e.target.closest(".formula-button");
        if (button) {
            var same = open && open.button === button;
            close(false);
            if (!same) { show(button); }
            e.preventDefault();
            return;
        }
        if (open && !open.pop.contains(e.target)) { close(false); }
    });
    document.addEventListener("keydown", function (e) {
        if (e.key === "Escape" && open) { close(true); }
    });
    window.addEventListener("resize", function () { close(false); });
    document.addEventListener("scroll", function () { if (open) { place(); } }, true);
})();
