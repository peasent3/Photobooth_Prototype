document.addEventListener("DOMContentLoaded", async () => {
    const screenButton = document.getElementById("tabletScreen");
    screenButton.hidden = !document.fullscreenEnabled;
    screenButton.onclick = async () => {
        try {
            if (document.fullscreenElement) await document.exitFullscreen();
            else await document.documentElement.requestFullscreen();
            document.getElementById("cameraDialog").close();
        } catch {
            screenButton.textContent = "Full screen unavailable";
        }
    };
    document.addEventListener("fullscreenchange", () => {
        screenButton.textContent = document.fullscreenElement ? "Exit full screen" : "Full screen";
    });
    try {
        const response = await fetch("/liveview/status", {cache: "no-store"});
        if (response.status === 403) return location.replace("/pair");
        if ((await response.json()).running) await connectCamera();
    } catch {
        showMessage("Check the Wi-Fi connection and refresh the booth.", "error");
    }
});
