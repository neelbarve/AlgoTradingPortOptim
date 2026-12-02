/* Settings number boxes take any typed value (step="any"). The − and + beside a box, and the up and down
   arrow keys in it, move it by that field's own step (data-step on the box), then commit the new value the
   way Enter commits a typed one. Dash loads every .js file in assets/ into the page. */
(function () {
    "use strict";
    var setValue = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set;

    function places(x) {
        var s = String(x);
        if (s.indexOf("e-") > -1) { return parseInt(s.split("e-")[1], 10); }
        return (s.split(".")[1] || "").length;
    }

    function nudge(box, dir) {
        var input = box.querySelector("input");
        var step = parseFloat(box.getAttribute("data-step"));
        if (!input || !isFinite(step)) { return; }
        var value = parseFloat(input.value);
        if (!isFinite(value)) { value = parseFloat(input.placeholder) || 0; }  // a blank strategy box starts from the general value it shows
        var next = value + dir * step;
        if (dir < 0 && value >= 0 && next < 0) { next = 0; }  // stepping down stops at 0; a typed negative is left alone
        next = parseFloat(next.toFixed(Math.min(10, Math.max(places(step), places(value)))));
        setValue.call(input, String(next));
        input.dispatchEvent(new Event("input", { bubbles: true }));
        input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    }

    document.addEventListener("click", function (e) {
        var button = e.target.closest && e.target.closest(".number-box .step-button");
        if (button) { nudge(button.closest(".number-box"), button.classList.contains("up") ? 1 : -1); }
    });

    document.addEventListener("keydown", function (e) {
        if (e.key !== "ArrowUp" && e.key !== "ArrowDown") { return; }
        var box = e.target.tagName === "INPUT" && e.target.closest(".number-box");
        if (box) {
            e.preventDefault();
            nudge(box, e.key === "ArrowUp" ? 1 : -1);
        }
    });

    // With step="any" the mouse wheel would move a focused box by 1; let it scroll the page instead.
    document.addEventListener("wheel", function (e) {
        var t = e.target;
        if (t && t.type === "number" && t === document.activeElement) { t.blur(); }
    }, { passive: true });
})();
