'use strict';
const MANIFEST = 'flutter-app-manifest';
const TEMP = 'flutter-temp-cache';
const CACHE_NAME = 'flutter-app-cache';

const RESOURCES = {"main.dart.js_9.part.js": "960cad4b7bbd478c41226a4173053d7d",
"index.html": "3327b057a7ad2184707c5dea1af3b288",
"/": "3327b057a7ad2184707c5dea1af3b288",
"manifest.json": "e77a3e97e8b9e5d4d7f3b52840e7dbc8",
"version.json": "2b521e10dfa0f067561de489a19d6620",
"main.dart.js_3.part.js": "b83ca8734ccb284f8a7af343d3fd51c5",
"robots.txt": "21d682146f41ccd993a046cb6159a572",
"main.dart.js_7.part.js": "fc690a542d4281c6b57f22f362461810",
"flutter.js": "24bc71911b75b5f8135c949e27a2984e",
"main.dart.js_13.part.js": "603517e77dc73bd9d46ff3f4559cde16",
"main.dart.js_4.part.js": "854929c838129705ae028c190e73e62e",
"main.dart.mjs": "9d97899a200a81c1835dfbebe10cabd7",
"assets/AssetManifest.bin": "435dbf3d63670b77f8e7782de9d172ba",
"assets/fonts/MaterialIcons-Regular.otf": "3b249cab1deb78a9418a6653c17a0752",
"assets/NOTICES": "fd13f333ad01922655dd10096165ae16",
"assets/AssetManifest.bin.json": "d5108ccc13dfa49e7fe95b016621b78d",
"assets/assets/data/github_correlacion.csv": "6ba78e7b3e66072eb82c51b2bfe53497",
"assets/assets/data/github_frameworks_history.json": "2b00b8458a8dc03793783db688137323",
"assets/assets/data/so_volumen_history.json": "6afa71f1abd650f75a6ba28bd9512733",
"assets/assets/data/so_volumen_preguntas.csv": "a64f977111c9cd611bafe79fc9724ece",
"assets/assets/data/reddit_sentimiento_public.json": "73c7a4317c6184d60ed3d08cbb059bce",
"assets/assets/data/reddit_temas_history.json": "9d6152657243c2d9e496d1b16b0f065a",
"assets/assets/data/github_commits_frameworks.csv": "19328f741f8d5daf23193ce12c8a3291",
"assets/assets/data/github_lenguajes_public.json": "a29626963da16d1ea6a4fe491dda9e00",
"assets/assets/data/so_aceptacion_history.json": "c13fd196a9a11f4bd00ac94ab1bad9bc",
"assets/assets/data/github_lenguajes.csv": "59cf1588091e1d7c8cb8234d5311a33e",
"assets/assets/data/so_tasa_aceptacion.csv": "d23224068130d28da307730ce05d2042",
"assets/assets/data/reddit_interseccion_history.json": "243e2040128d5df21e936c107fa8f64b",
"assets/assets/data/github_correlacion_history.json": "a50caf73f4f55da8af7fda31740c630f",
"assets/assets/data/history_index.json": "43b0902bcb661b21e4fb0b5c6431757c",
"assets/assets/data/home_highlights.json": "fe6a5dcf8c17b4e71229dbf5e5ec45a3",
"assets/assets/data/so_tendencias_mensuales.csv": "e15a3592a01c75c77a3f3c186455125e",
"assets/assets/data/so_tendencias_history.json": "ffadd28e5cc18593bccc575c835f786b",
"assets/assets/data/run_manifest.json": "ec51eb8117e8ce669e3868bf4f928c8f",
"assets/assets/images/Go-logo.png": "be58bda8dfeee8a622ba49e4b3e64ad7",
"assets/assets/images/Java-logo.png": "a41ac8c68b5c0a693474e886e3e5eadd",
"assets/assets/images/Laravel-logo.png": "76234882fcf6c5f148c102eda3703f06",
"assets/assets/images/cpp-logo.png": "d8c6efc0dced4d5c642a7b2329b34f9c",
"assets/assets/images/TypeScript-logo.png": "5c1d5f3aecec92f3db825d0f89c30499",
"assets/assets/images/Vue-logo.png": "321dcf336ec56f6e8f48e45bf480d545",
"assets/assets/images/React-logo.png": "1d3c6131372dc45f3e4ce71a687022af",
"assets/assets/images/JavaScript-logo.png": "246b02016c7ff2d3400eb8f4f884e7a5",
"assets/assets/images/Express-logo.jpeg": "7d5239586cea249870dee64802e87bdd",
"assets/assets/images/python_logo.png": "cc177c25264e532d947ec8f4d5a2e740",
"assets/assets/images/angular_logo.png": "15653e1cbdd7e25ff7e9754a98c6fafd",
"assets/assets/images/svelte-logo.png": "ba9b1e00b5e9307cdc50a30ddfec33d2",
"assets/assets/images/Rust-logo.png": "be4800529cbac91be586f5cd5f462136",
"assets/assets/images/Spring-logo.png": "f8b57c34e0293d5ef3ccffabf8e20020",
"assets/assets/images/csharp-logo.png": "f4b7ac91a9510255ab54e7dd7e39026e",
"assets/assets/images/FastAPI-logo.png": "57a1091211dd2fd65b9387d026f81145",
"assets/assets/images/nextjs-logo.png": "9ce6a3a40c8b999ca2e295d922521141",
"assets/assets/images/deepseek_logo.png": "10b98f81c4d7aa228eafe15f636f55b7",
"assets/assets/images/brand/logo-tech-trends.png": "adecc20cd408ddf69694d71555c62de6",
"assets/assets/images/django-logo.png": "82a03371931d0649de809847f839d41d",
"assets/assets/images/Kotlin-logo.png": "c66281251163d1c4b5f6a68b78ae5b54",
"assets/assets/images/PHP-logo.png": "a1b506b18b108e0cd167e21fab03e2b0",
"assets/assets/images/chatgpt-logo.png": "1096f5623e992e09a5b25127e769926f",
"assets/shaders/stretch_effect.frag": "40d68efbbf360632f614c731219e95f0",
"assets/shaders/ink_sparkle.frag": "ecc85a2e95f5e9f53123dcaf8cb9b6ce",
"assets/packages/cupertino_icons/assets/CupertinoIcons.ttf": "33b7d9392238c04c131b6ce224e13711",
"assets/FontManifest.json": "dc3d03800ccca4601324923c0b1d6d57",
"main.dart.js_12.part.js": "b4ed6fd1a660caf55b7829afbe845470",
"icons/Icon-192.png": "ac9a721a12bbc803b44f645561ecb1e1",
"icons/Icon-512.png": "96e752610906ba2a93c65f8abe1645f1",
"icons/Icon-maskable-512.png": "301a7604d45b3e739efc881eb04896ea",
"icons/Icon-maskable-192.png": "c457ef57daa1d16f64b27b786ec2ea3c",
"main.dart.js_15.part.js": "8267ad7e73022d73edb9263bbcc717f2",
"main.dart.wasm": "f929c155a5ef4b1329462313077c06bf",
"main.dart.js_11.part.js": "61645c214bcc22f4e79d45fb05307b6a",
"canvaskit/skwasm.js": "8060d46e9a4901ca9991edd3a26be4f0",
"canvaskit/skwasm_heavy.js": "740d43a6b8240ef9e23eed8c48840da4",
"canvaskit/chromium/canvaskit.js": "a80c765aaa8af8645c9fb1aae53f9abf",
"canvaskit/chromium/canvaskit.js.symbols": "e2d09f0e434bc118bf67dae526737d07",
"canvaskit/chromium/canvaskit.wasm": "a726e3f75a84fcdf495a15817c63a35d",
"canvaskit/skwasm_heavy.js.symbols": "0755b4fb399918388d71b59ad390b055",
"canvaskit/canvaskit.js": "8331fe38e66b3a898c4f37648aaf7ee2",
"canvaskit/skwasm.js.symbols": "3a4aadf4e8141f284bd524976b1d6bdc",
"canvaskit/canvaskit.js.symbols": "a3c9f77715b642d0437d9c275caba91e",
"canvaskit/skwasm.wasm": "7e5f3afdd3b0747a1fd4517cea239898",
"canvaskit/skwasm_heavy.wasm": "b0be7910760d205ea4e011458df6ee01",
"canvaskit/canvaskit.wasm": "9b6a7830bf26959b200594729d73538e",
"favicon.png": "5dcef449791fa27946b3d35ad8803796",
"main.dart.js_8.part.js": "d0fc46a97116a9536173adf3c5ada391",
"404.html": "f1d0a658185caf17bf3913fa934fe155",
"main.dart.js_10.part.js": "6f002fbe04f8d654123dd3e22a59ac5a",
"flutter_bootstrap.js": "e3763bebd8775d91fd906eec468f6e27",
"main.dart.js_5.part.js": "490dca16d3d852b6c0ed810ea83fc8ed",
"main.dart.js": "e3767c4dbbc5f25672ae2fba316c856c",
"main.dart.js_2.part.js": "a45710f955b32d5103ec8d83f0ed8019",
"sitemap.xml": "b8a97d73641c41e2f154b12b006b47e2",
"main.dart.js_6.part.js": "1d97fd913192c08b98bcb2c4601a8fe9",
"main.dart.js_1.part.js": "1bdedac4e9029c64ff943929e98fc270",
"main.dart.js_14.part.js": "b9065f063f69a1c66aa647715dc06596"};
// The application shell files that are downloaded before a service worker can
// start.
const CORE = ["main.dart.js",
"main.dart.wasm",
"main.dart.mjs",
"index.html",
"flutter_bootstrap.js",
"assets/AssetManifest.bin.json",
"assets/FontManifest.json"];

// During install, the TEMP cache is populated with the application shell files.
self.addEventListener("install", (event) => {
  self.skipWaiting();
  return event.waitUntil(
    caches.open(TEMP).then((cache) => {
      return cache.addAll(
        CORE.map((value) => new Request(value, {'cache': 'reload'})));
    })
  );
});
// During activate, the cache is populated with the temp files downloaded in
// install. If this service worker is upgrading from one with a saved
// MANIFEST, then use this to retain unchanged resource files.
self.addEventListener("activate", function(event) {
  return event.waitUntil(async function() {
    try {
      var contentCache = await caches.open(CACHE_NAME);
      var tempCache = await caches.open(TEMP);
      var manifestCache = await caches.open(MANIFEST);
      var manifest = await manifestCache.match('manifest');
      // When there is no prior manifest, clear the entire cache.
      if (!manifest) {
        await caches.delete(CACHE_NAME);
        contentCache = await caches.open(CACHE_NAME);
        for (var request of await tempCache.keys()) {
          var response = await tempCache.match(request);
          await contentCache.put(request, response);
        }
        await caches.delete(TEMP);
        // Save the manifest to make future upgrades efficient.
        await manifestCache.put('manifest', new Response(JSON.stringify(RESOURCES)));
        // Claim client to enable caching on first launch
        self.clients.claim();
        return;
      }
      var oldManifest = await manifest.json();
      var origin = self.location.origin;
      for (var request of await contentCache.keys()) {
        var key = request.url.substring(origin.length + 1);
        if (key == "") {
          key = "/";
        }
        // If a resource from the old manifest is not in the new cache, or if
        // the MD5 sum has changed, delete it. Otherwise the resource is left
        // in the cache and can be reused by the new service worker.
        if (!RESOURCES[key] || RESOURCES[key] != oldManifest[key]) {
          await contentCache.delete(request);
        }
      }
      // Populate the cache with the app shell TEMP files, potentially overwriting
      // cache files preserved above.
      for (var request of await tempCache.keys()) {
        var response = await tempCache.match(request);
        await contentCache.put(request, response);
      }
      await caches.delete(TEMP);
      // Save the manifest to make future upgrades efficient.
      await manifestCache.put('manifest', new Response(JSON.stringify(RESOURCES)));
      // Claim client to enable caching on first launch
      self.clients.claim();
      return;
    } catch (err) {
      // On an unhandled exception the state of the cache cannot be guaranteed.
      console.error('Failed to upgrade service worker: ' + err);
      await caches.delete(CACHE_NAME);
      await caches.delete(TEMP);
      await caches.delete(MANIFEST);
    }
  }());
});
// The fetch handler redirects requests for RESOURCE files to the service
// worker cache.
self.addEventListener("fetch", (event) => {
  if (event.request.method !== 'GET') {
    return;
  }
  var origin = self.location.origin;
  var key = event.request.url.substring(origin.length + 1);
  // Redirect URLs to the index.html
  if (key.indexOf('?v=') != -1) {
    key = key.split('?v=')[0];
  }
  if (event.request.url == origin || event.request.url.startsWith(origin + '/#') || key == '') {
    key = '/';
  }
  // If the URL is not the RESOURCE list then return to signal that the
  // browser should take over.
  if (!RESOURCES[key]) {
    return;
  }
  // If the URL is the index.html, perform an online-first request.
  if (key == '/') {
    return onlineFirst(event);
  }
  event.respondWith(caches.open(CACHE_NAME)
    .then((cache) =>  {
      return cache.match(event.request).then((response) => {
        // Either respond with the cached resource, or perform a fetch and
        // lazily populate the cache only if the resource was successfully fetched.
        return response || fetch(event.request).then((response) => {
          if (response && Boolean(response.ok)) {
            cache.put(event.request, response.clone());
          }
          return response;
        });
      })
    })
  );
});
self.addEventListener('message', (event) => {
  // SkipWaiting can be used to immediately activate a waiting service worker.
  // This will also require a page refresh triggered by the main worker.
  if (event.data === 'skipWaiting') {
    self.skipWaiting();
    return;
  }
  if (event.data === 'downloadOffline') {
    downloadOffline();
    return;
  }
});
// Download offline will check the RESOURCES for all files not in the cache
// and populate them.
async function downloadOffline() {
  var resources = [];
  var contentCache = await caches.open(CACHE_NAME);
  var currentContent = {};
  for (var request of await contentCache.keys()) {
    var key = request.url.substring(origin.length + 1);
    if (key == "") {
      key = "/";
    }
    currentContent[key] = true;
  }
  for (var resourceKey of Object.keys(RESOURCES)) {
    if (!currentContent[resourceKey]) {
      resources.push(resourceKey);
    }
  }
  return contentCache.addAll(resources);
}
// Attempt to download the resource online before falling back to
// the offline cache.
function onlineFirst(event) {
  return event.respondWith(
    fetch(event.request).then((response) => {
      return caches.open(CACHE_NAME).then((cache) => {
        cache.put(event.request, response.clone());
        return response;
      });
    }).catch((error) => {
      return caches.open(CACHE_NAME).then((cache) => {
        return cache.match(event.request).then((response) => {
          if (response != null) {
            return response;
          }
          throw error;
        });
      });
    })
  );
}
