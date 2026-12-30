(() => {
    const image = document.getElementById("liveview");
    const mirror = document.getElementById("mirrorPreview");
    const camera = document.getElementById("statusDot");
    const results = document.getElementById("collagePreviewOverlay");
    const message = document.createElement("span");
    message.setAttribute("role", "status");
    message.style.cssText = "position:absolute;bottom:5%;left:50%;transform:translateX(-50%);z-index:5;background:#163957;color:white;padding:.5rem 1rem;border-radius:1rem;pointer-events:none";
    message.hidden = true;
    image.parentElement.append(message);

    const key = "photobean.mirrorPreview";
    function applyMirror() {
        image.style.scale = mirror.checked ? "-1 1" : "";
    }
    try {
        mirror.checked = localStorage.getItem(key) === "true";
    } catch { /* Storage may be disabled in kiosk mode. */ }
    applyMirror();
    mirror.addEventListener("change", () => {
        applyMirror();
        try { localStorage.setItem(key, String(mirror.checked)); } catch {}
    });

    let mode = "";
    let timer;
    let lastOpen;
    let sequence;
    let lastChange;
    let failed;
    function openStream() {
        failed = false;
        lastOpen = lastChange = Date.now();
        image.src = "/liveview?mode=" + mode + "&start=" + lastOpen;
    }
    image.addEventListener("error", () => {
        if (mode) failed = true;
    });

    async function check(stream) {
        try {
            const response = await fetch("/liveview/status", {
                cache: "no-store", signal: AbortSignal.timeout(3000)
            });
            if (!response.ok) throw new Error("Status unavailable");
            const state = await response.json();
            if (stream !== image.src || !mode) return;
            if (state.capturing || sequence !== state.sequence) {
                sequence = state.sequence;
                lastChange = Date.now();
            }
            const stalled = failed || state.frozen || Date.now() - lastChange >= 4000;
            message.hidden = state.capturing || (state.running && !stalled);
            message.textContent = state.running ? "Preview stalled. Retrying…" : "Reconnect the camera";
            if (state.running && !state.capturing && stalled && Date.now() - lastOpen >= 5000) {
                openStream();
            }
        } catch {
            if (stream !== image.src || !mode) return;
            message.textContent = "Checking camera connection…";
            message.hidden = false;
            failed = true;
        }
        timer = setTimeout(() => check(image.src), 2000);
    }

    function update(event) {
        const visible = event?.type !== "pagehide" && !document.hidden &&
            camera.classList.contains("connected") && !results.classList.contains("visible");
        const next = visible ?
            (document.body.classList.contains("booth-session-active") ? "session" : "idle") : "";
        if (mode === next) return;
        mode = next;
        clearTimeout(timer);
        message.hidden = true;
        if (!mode) {
            image.removeAttribute("src");
            return;
        }
        openStream();
        timer = setTimeout(() => check(image.src), 2000);
    }
    const observer = new MutationObserver(update);
    for (const element of [camera, results, document.body]) {
        observer.observe(element, { attributeFilter: ["class"] });
    }
    document.addEventListener("visibilitychange", update);
    window.addEventListener("pagehide", update);
    window.addEventListener("pageshow", update);
    update();
})();
