const LOCATION_TIMEOUT_MS = 10000;

export function captureLocation() {
  if (!navigator.geolocation) {
    return Promise.resolve({ location: null, error: "This browser does not provide geolocation." });
  }

  return new Promise((resolve) => {
    let finished = false;
    const finish = (result) => {
      if (finished) return;
      finished = true;
      window.clearTimeout(timer);
      resolve(result);
    };
    const timer = window.setTimeout(
      () => finish({ location: null, error: "The location request timed out." }),
      LOCATION_TIMEOUT_MS + 1000,
    );

    try {
      navigator.geolocation.getCurrentPosition(
        (position) => finish({
          location: {
            latitude: position.coords.latitude,
            longitude: position.coords.longitude,
            accuracy_m: position.coords.accuracy,
          },
          error: null,
        }),
        (error) => {
          const message = error.code === 1
            ? "Location permission was denied or the site is not using a secure connection."
            : error.code === 3
              ? "The location request timed out."
              : "The device could not determine its location.";
          finish({ location: null, error: message });
        },
        { enableHighAccuracy: false, maximumAge: 0, timeout: LOCATION_TIMEOUT_MS },
      );
    } catch (_error) {
      finish({ location: null, error: "The browser could not access geolocation." });
    }
  });
}

export function formatLocation(location) {
  if (!location || !Number.isFinite(Number(location.latitude)) || !Number.isFinite(Number(location.longitude))) {
    return "Not captured";
  }
  const coordinates = `${Number(location.latitude).toFixed(6)}, ${Number(location.longitude).toFixed(6)}`;
  const accuracy = location.accuracy_m == null ? Number.NaN : Number(location.accuracy_m);
  return Number.isFinite(accuracy) && accuracy >= 0 ? `${coordinates} (accuracy ±${Math.round(accuracy)} m)` : coordinates;
}