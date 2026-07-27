export function priceColor(value, minimum, maximum) {
  if (!Number.isFinite(value) || !Number.isFinite(minimum) || !Number.isFinite(maximum)) {
    return "hsl(35 8% 55%)";
  }
  const ratio = maximum === minimum ? 0.5 : (value - minimum) / (maximum - minimum);
  const clamped = Math.max(0, Math.min(1, ratio));
  if (clamped === 0) return "hsl(153 54% 28%)";
  if (clamped === 1) return "hsl(10 62% 52%)";
  const hue = Math.round(153 - clamped * 143);
  const saturation = Math.round(54 + clamped * 8);
  const lightness = Math.round(28 + clamped * 24);
  return `hsl(${hue} ${saturation}% ${lightness}%)`;
}


export function radiusForCount(count) {
  const ratio = Math.max(0, Math.min(1, (count - 5) / 495));
  return 8 + 18 * Math.sqrt(ratio);
}


function formatYen(value) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "JPY",
    maximumFractionDigits: 0,
  }).format(value);
}


export function createStationMap(container, { center, zoom }) {
  if (!globalThis.L) {
    container.classList.add("map-unavailable");
    container.textContent = "Map tiles unavailable. Station-area data remains in the charts.";
    return { update() {} };
  }
  const map = globalThis.L.map(container, {
    center,
    zoom,
    scrollWheelZoom: false,
    preferCanvas: true,
  });
  globalThis.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 18,
    attribution: "© OpenStreetMap contributors",
  }).addTo(map);
  const layer = globalThis.L.layerGroup().addTo(map);

  return {
    update(points, nextCenter = center, nextZoom = zoom) {
      layer.clearLayers();
      map.setView(nextCenter, nextZoom);
      const values = points.map((point) => point.medianPricePerSqm);
      const minimum = Math.min(...values);
      const maximum = Math.max(...values);
      for (const point of points) {
        const circle = globalThis.L.circleMarker(
          [point.latitude, point.longitude],
          {
            radius: radiusForCount(point.count),
            fillColor: priceColor(point.medianPricePerSqm, minimum, maximum),
            fillOpacity: 0.78,
            color: "#ffffff",
            weight: 1.5,
          },
        );
        circle.bindPopup(
          `<strong>${point.station_ja}</strong><br>${formatYen(point.medianPricePerSqm)}/m²<br>${point.count.toLocaleString("en-US")} transactions`,
        );
        circle.addTo(layer);
      }
      window.setTimeout(() => map.invalidateSize(), 0);
    },
  };
}
