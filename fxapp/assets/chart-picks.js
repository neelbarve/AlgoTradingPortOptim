/* A click on a trade marker on a chart with trades (fxapp/charts.py) picks the trades it shows. The marker's
   customdata, "<book>::<ref>,<ref>", goes to the "chart-pick" store with the chart's name, and the page opens those
   trades in their list. The charts hover a whole day at a time, so Plotly reports a click anywhere on that day; only a
   click within reach of a marker counts, so a double-click on the plot still just resets the zoom. Dash loads every
   .js file in assets/ into the page. */
(function () {
    "use strict";
    var REACH = 12;  // pixels from a marker's centre

    function chartName(gd) {
        var holder = gd.closest('[id*="fx-timechart"]');
        if (!holder) { return null; }
        try { return JSON.parse(holder.id).name; } catch (e) { return null; }
    }

    function attach(gd) {
        if (gd.__fxPicks || typeof gd.on !== "function") { return; }
        gd.__fxPicks = true;
        gd.on("plotly_click", function (data) {
            var ev = data && data.event, name = chartName(gd), dc = window.dash_clientside;
            if (!ev || !name || !dc || typeof dc.set_props !== "function") { return; }
            var box = gd.getBoundingClientRect(), picks = [];
            (data.points || []).forEach(function (p) {
                var cd = p.customdata;
                if (typeof cd !== "string" || cd.indexOf("::") < 0 || !p.xaxis || !p.yaxis) { return; }
                var px = box.left + p.xaxis._offset + p.xaxis.d2p(p.x);
                var py = box.top + p.yaxis._offset + p.yaxis.d2p(p.y);
                if (Math.abs(ev.clientX - px) <= REACH && Math.abs(ev.clientY - py) <= REACH) { picks.push(cd); }
            });
            if (picks.length) { dc.set_props("chart-pick", {data: {chart: name, picks: picks, at: Date.now()}}); }
        });
    }

    // A chart is drawn after the page; hook it the first time the mouse comes over it.
    document.addEventListener("mouseover", function (e) {
        var gd = e.target && e.target.closest && e.target.closest(".js-plotly-plot");
        if (gd && gd.closest('[id*="fx-timechart"]')) { attach(gd); }
    }, true);
})();
