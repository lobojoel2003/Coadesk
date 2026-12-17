/* District map: building footprints coloured by historic status.
   data-mode="browse" shows popups; data-mode="select" lets an owner pick a building. */
(function () {
  "use strict";

  var FILL = { landmark: "#c9a23a", contributing: "#9b3b2a", non_contributing: "#9aa3a3", vacant: "#d8d1c0" };
  var EDGE = { landmark: "#8a6414", contributing: "#6e281c", non_contributing: "#6f7979", vacant: "#a59d8a" };

  function escapeHtml(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function baseStyle(feature) {
    var s = feature.properties.status;
    return { color: EDGE[s] || "#555", weight: 1, fillColor: FILL[s] || "#999", fillOpacity: 0.88 };
  }

  function init(el) {
    if (!window.L) { return; }
    var tiles = el.dataset.tiles;
    var map = L.map(el, {
      scrollWheelZoom: false,
      attributionControl: Boolean(tiles),
      zoomSnap: 0.25
    }).setView([parseFloat(el.dataset.lat), parseFloat(el.dataset.lng)], parseInt(el.dataset.zoom, 10) || 16);
    if (tiles) {
      L.tileLayer(tiles, { maxZoom: 19, attribution: el.dataset.attribution || "" }).addTo(map);
    }
    var mode = el.dataset.mode || "browse";
    var layersById = {};
    var selectedId = el.dataset.selected ? String(el.dataset.selected) : null;

    function highlight(id) {
      Object.keys(layersById).forEach(function (key) {
        var layer = layersById[key];
        var style = baseStyle(layer.feature);
        if (key === String(id)) {
          style = { color: "#1d2a2c", weight: 3, fillColor: "#2f5d50", fillOpacity: 1 };
          if (layer.bringToFront) { layer.bringToFront(); }
        }
        if (layer.setStyle) { layer.setStyle(style); }
      });
    }

    fetch(el.dataset.geojson, { headers: { Accept: "application/json" } })
      .then(function (response) { return response.json(); })
      .then(function (data) {
        var bounds = null;
        var district = data.district || {};
        if (district.boundary) {
          var boundary = L.geoJSON(district.boundary, {
            interactive: false,
            style: { color: "#9b3b2a", weight: 2, dashArray: "6 6", fillColor: "#f5e6e1", fillOpacity: tiles ? 0.08 : 0.45 }
          }).addTo(map);
          bounds = boundary.getBounds();
        }
        if (district.streets && !tiles) {
          L.geoJSON(district.streets, { interactive: false, style: { color: "#ddd3bf", weight: 17, lineCap: "round" } }).addTo(map);
          L.geoJSON(district.streets, {
            interactive: false,
            style: { color: "#fffdf8", weight: 13, lineCap: "round" },
            onEachFeature: function (feature) {
              var props = feature.properties || {};
              var coords = feature.geometry && feature.geometry.coordinates;
              if (!props.name || !coords || coords.length < 2) { return; }
              var at = typeof props.label_at === "number" ? props.label_at : 0.5;
              var a = coords[0];
              var b = coords[coords.length - 1];
              var latlng = L.latLng(a[1] + (b[1] - a[1]) * at, a[0] + (b[0] - a[0]) * at);
              L.tooltip({ permanent: true, direction: "center", className: "map-street-label", interactive: false })
                .setLatLng(latlng)
                .setContent(escapeHtml(props.name))
                .addTo(map);
            }
          }).addTo(map);
        }
        var buildings = L.geoJSON(data, {
          style: baseStyle,
          pointToLayer: function (feature, latlng) {
            return L.circleMarker(latlng, { radius: 7 });
          },
          onEachFeature: function (feature, layer) {
            var p = feature.properties;
            layersById[String(p.id)] = layer;
            layer.bindTooltip(escapeHtml(p.address), { direction: "top", sticky: true });
            if (mode === "select") {
              layer.on("click", function () {
                selectedId = String(p.id);
                highlight(selectedId);
                document.dispatchEvent(new CustomEvent("coadesk:property-selected", { detail: p }));
              });
            } else {
              var meta = [p.status_label, p.style, p.date].filter(Boolean).map(escapeHtml).join(" · ");
              layer.bindPopup(
                "<strong>" + escapeHtml(p.address) + "</strong><br><span>" + meta + "</span><br>" +
                '<a href="' + escapeHtml(p.url) + '">Property history</a> · <a href="' + escapeHtml(p.apply_url) + '">Apply for work</a>'
              );
            }
          }
        }).addTo(map);
        if (!bounds && buildings.getLayers().length) { bounds = buildings.getBounds(); }
        if (bounds && bounds.isValid()) { map.fitBounds(bounds, { padding: [18, 18] }); }
        if (selectedId) {
          highlight(selectedId);
          var chosen = layersById[selectedId];
          if (chosen && el.dataset.focus === "true" && chosen.getBounds) { map.fitBounds(chosen.getBounds(), { maxZoom: 18 }); }
        }
      })
      .catch(function () {
        el.insertAdjacentHTML("beforeend", '<p class="muted" style="padding:1rem">The map could not be loaded.</p>');
      });

    document.addEventListener("coadesk:select-property", function (event) {
      selectedId = event.detail && event.detail.id ? String(event.detail.id) : null;
      highlight(selectedId);
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("[data-map]").forEach(init);
  });
})();
