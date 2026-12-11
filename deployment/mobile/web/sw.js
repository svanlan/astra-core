const CACHE_NAME = "astra-mobile-2100-relaychunk-v10";
const SHELL_ASSETS = [
  "/",
  "/index.html",
  "/tokens.css",
  "/app.css",
  "/app.js",
  "/visuals.js",
  "/media_bridge.js",
  "/manifest.webmanifest",
  "/icons/icon-180.png",
  "/icons/icon-192.png",
  "/icons/icon-512.png",
  "/fonts/Rajdhani-Regular.ttf",
  "/fonts/Rajdhani-Medium.ttf",
  "/fonts/Rajdhani-SemiBold.ttf"
];

const seenDeliveries = new Set();

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_ASSETS)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (url.origin !== self.location.origin) {
    return;
  }
  if (url.pathname.startsWith("/mobile-api/") || url.pathname === "/m1-check") {
    return;
  }
  if (event.request.method !== "GET") {
    return;
  }
  event.respondWith(
    fetch(event.request)
      .then((response) => {
        if (response && response.ok) {
          const copy = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, copy));
        }
        return response;
      })
      .catch(() => caches.match(event.request).then((cached) => cached || caches.match("/index.html")))
  );
});

self.addEventListener("push", (event) => {
  let payload = {
    title: "ASTRA",
    body: "Open ASTRA MOBILE for a system update.",
    delivery_id: "",
    subscription_id: ""
  };
  try {
    if (event.data) {
      const parsed = event.data.json();
      if (parsed && typeof parsed === "object") {
        payload = { ...payload, ...parsed };
      }
    }
  } catch (_) {
    // Keep redacted fallback payload if parsing fails.
  }

  const deliveryId = String(payload.delivery_id || "");
  if (deliveryId && seenDeliveries.has(deliveryId)) {
    return;
  }
  if (deliveryId) {
    seenDeliveries.add(deliveryId);
    if (seenDeliveries.size > 128) {
      const first = seenDeliveries.values().next().value;
      seenDeliveries.delete(first);
    }
  }

  event.waitUntil(
    self.registration.showNotification(String(payload.title || "ASTRA"), {
      body: String(payload.body || "Open ASTRA MOBILE for a system update."),
      icon: "/icons/icon-192.png",
      badge: "/icons/icon-192.png",
      tag: deliveryId || "astra-mobile-alert",
      data: {
        delivery_id: deliveryId,
        subscription_id: String(payload.subscription_id || ""),
        received_at: Date.now()
      }
    })
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const data = event.notification.data || {};
  const params = new URLSearchParams();
  if (data.delivery_id) params.set("delivery_id", data.delivery_id);
  if (data.subscription_id) params.set("subscription_id", data.subscription_id);
  const targetUrl = params.toString() ? `/?${params.toString()}` : "/";

  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((clients) => {
      for (const client of clients) {
        if ("focus" in client) {
          client.postMessage({
            type: "ASTRA_NOTIFICATION_CLICK",
            delivery_id: data.delivery_id || "",
            subscription_id: data.subscription_id || ""
          });
          return client.focus();
        }
      }
      return self.clients.openWindow(targetUrl);
    })
  );
});

self.addEventListener("pushsubscriptionchange", (event) => {
  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((clients) => {
      for (const client of clients) {
        client.postMessage({ type: "ASTRA_SUBSCRIPTION_CHANGED" });
      }
    })
  );
});
