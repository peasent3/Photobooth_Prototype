/* ============================================================
   PHOTO BEAN
   MAIN PHOTOBOOTH JAVASCRIPT
============================================================ */


/* ============================================================
   STATE
============================================================ */

let sessionActive = false;

let photoCount = 0;

let cameraConnected = false;

let automationRunning = false;

let currentBoothPhase = "idle";

let currentGalleryUrl = null;


/* ============================================================
   SHORTCUT
============================================================ */

const $ = id =>
    document.getElementById(id);


/* ============================================================
   ELEMENT REFERENCES
============================================================ */

let statusElement;

let statusDot;

let messageElement;

let startButton;

let countdownOverlay;

let countdownNumber;

let flash;

let collageOverlay;

let collageImage;

let printButton;

let retakeButton;

let menuButton;

let beanSpeech;

let digitalGalleryPanel;

let digitalGalleryUnavailable;

let qrCodeContainer;

let galleryLink;

let galleryReadyMessage;


/* ============================================================
   BOOTH PHASE
============================================================ */

function setBoothPhase(
    phase,
    animate = true
) {

    if (
        ![
            "idle",
            "session",
            "complete"
        ].includes(phase)
    ) {
        return;
    }


    const transition =
        $("phaseTransition");


    const label =
        $("phaseLabel");


    const apply = () => {

        document.body.classList.remove(
            "phase-idle",
            "phase-session",
            "phase-complete"
        );


        document.body.classList.add(
            `phase-${phase}`
        );


        currentBoothPhase =
            phase;


        if (label) {

            if (phase === "idle") {

                label.textContent =
                    "READY";

            }

            else if (
                phase === "session"
            ) {

                label.textContent =
                    "PHOTO SESSION";

            }

            else {

                label.textContent =
                    "COMPLETE";

            }

        }

    };


    if (
        !animate
        || !transition
    ) {

        apply();

        return;

    }


    transition.className =
        "phase-transition";


    void transition.offsetWidth;


    transition.classList.add(
        `to-${phase}`
    );


    setTimeout(
        apply,
        400
    );


    setTimeout(
        () => {

            transition.className =
                "phase-transition";

        },
        900
    );

}


/* ============================================================
   PHOTO BEAN STATE
============================================================ */

function setBeanMessage(message) {
    if (beanSpeech) beanSpeech.textContent = message;
}

/* ============================================================
   RESET PHOTO BEAN
============================================================ */

function resetBean() {

    setBeanMessage(cameraConnected
            ? "Ready when you are! Press Start Photo Session."
            : "Connect the camera and I'll get us ready!"

    );

}


/* ============================================================
   PHOTO BEAN ERROR
============================================================ */

function showBeanError(
    message
) {

    setBeanMessage(message
        || "Something went wrong."

    );

}


/* ============================================================
   STATUS
============================================================ */

function setStatus(
    message
) {

    if (statusElement) {

        statusElement.textContent =
            message;

    }

}


/* ============================================================
   CONNECTION INDICATOR
============================================================ */

function setConnectionIndicator(
    connected
) {

    if (statusDot) {

        statusDot.classList.toggle(
            "connected",
            connected
        );

    }

}


/* ============================================================
   MESSAGE
============================================================ */

function showMessage(
    message,
    type = ""
) {

    if (!messageElement) {
        return;
    }


    messageElement.textContent =
        message;


    messageElement.className =
        "message " + type;
    $("connectionMessage").textContent = message;

}


/* ============================================================
   SESSION UI
============================================================ */

function setSessionUI(
    active
) {

    document.body.classList.toggle(
        "booth-session-active",
        active
    );

}


/* ============================================================
   SLEEP
============================================================ */

const sleep = milliseconds =>
    new Promise(
        resolve =>
            setTimeout(
                resolve,
                milliseconds
            )
    );


/* ============================================================
   CONNECT CAMERA
============================================================ */

async function connectCamera() {

    if (cameraConnected) {
        return;
    }


    setStatus(
        "Connecting to camera..."
    );


    showMessage(
        "Connecting to Sony α7C II..."
    );


    setBeanMessage("Connecting to the camera..."
    );


    try {

        const response =
            await fetch(
                "/connect",
                {
                    method: "POST"
                }
            );


        const data =
            await response.json();


        if (
            !response.ok
            || !data.success
        ) {

            throw new Error(
                data.message
                || "Camera connection failed."
            );

        }


        cameraConnected =
            true;


        setConnectionIndicator(
            true
        );


        setStatus(
            "Camera connected"
        );


        if ($("noCamera")) {

            $("noCamera").style.display =
                "none";

        }


        startButton.disabled =
            false;


        showMessage(
            "Camera ready. Press Start session.",
            "success"
        );


        setBeanMessage("Camera connected! Let's take some photos!"
        );


        setTimeout(
            resetBean,
            1500
        );

    }

    catch (error) {

        cameraConnected =
            false;


        setConnectionIndicator(
            false
        );


        setStatus(
            "Camera connection failed"
        );


        startButton.disabled =
            true;


        showMessage(
            error.message,
            "error"
        );


        showBeanError(
            "I couldn't connect to the camera."
        );

    }

}


/* ============================================================
   DISCONNECT CAMERA
============================================================ */

async function disconnectCamera() {

    if (automationRunning) {

        showMessage(
            "Please wait until the session finishes.",
            "error"
        );

        return;

    }


    try {

        const response =
            await fetch(
                "/disconnect",
                {
                    method: "POST"
                }
            );


        const data =
            await response.json();


        if (
            !response.ok
            || data.success === false
        ) {

            throw new Error(
                data.message
                || "Could not disconnect camera."
            );

        }


        cameraConnected =
            false;


        sessionActive =
            false;


        setConnectionIndicator(
            false
        );


        setStatus(
            "Camera disconnected"
        );


        if ($("noCamera")) {

            $("noCamera").style.display =
                "flex";

        }


        startButton.disabled =
            true;


        showMessage(
            "Camera disconnected."
        );


        setBeanMessage("Camera disconnected. I'll wait here!"
        );

    }

    catch (error) {

        showMessage(
            error.message,
            "error"
        );


        showBeanError(
            error.message
        );

    }

}


/* ============================================================
   START PHOTO SESSION
============================================================ */

let selectedLayout = "style-e";
let completedLayout = selectedLayout;
let layoutReturnFocus = null;

const poseCount = () => selectedLayout === "style-e" ? 4 : 3;
let styleETimer;
let styleEEditable = false;
function styleECaption() {
    return {title: $("styleETitle").value, subtitle: $("styleESubtitle").value};
}
function previewStyleE() {
    clearTimeout(styleETimer);
    styleETimer = setTimeout(() => {
        $("styleEPreview").src = "/layout-preview/style-e?" + new URLSearchParams(styleECaption());
    }, 200);
}

function chooseLayout(layout) {
    selectedLayout = layout;
    $("step4").hidden = layout !== "style-e";
    $("styleECaption").hidden = layout !== "style-e" || !styleEEditable;
    photoCount = 0;
    resetPhotoSteps();
    updatePhotoCount();
    $("selectedLayoutLabel").textContent = layout === "style-e" ? "Style E · 6×4" : layout === "2x6" ? "2×6 Photo Strip" : "4×6 Collage";
    document.querySelectorAll(".layout-card").forEach(card => {
        const selected = card.dataset.layout === layout;
        card.classList.toggle("selected", selected);
        card.setAttribute("aria-pressed", String(selected));
    });
    $("confirmLayoutButton").textContent = `Start ${layout === "style-e" ? "Style E" : layout === "2x6" ? "2×6" : "4×6"} Session`;
}

function openLayoutChooser() {
    if (automationRunning) return;
    layoutReturnFocus = document.activeElement;
    fetch("/style-e-caption-mode", {cache: "no-store"})
        .then(response => response.json())
        .then(({editable}) => {
            styleEEditable = editable;
            $("styleECaption").hidden = selectedLayout !== "style-e" || !editable;
        }).catch(() => { $("styleECaption").hidden = true; });
    const previewTime = Date.now();
    document.querySelectorAll(".layout-card img").forEach(img => {
        if (img.closest(".layout-card").dataset.layout === "2x6") {
            img.onerror = () => {
                img.onerror = null;
                img.src = "/static/pasko-strip-preview.png";
            };
        }
        if (img.id === "styleEPreview") return previewStyleE();
        img.src = `/layout-preview/${img.closest(".layout-card").dataset.layout}?t=${previewTime}`;
    });
    $("layoutChooser").hidden = false;
    document.querySelector(".layout-card.selected").focus();
}

function closeLayoutChooser() {
    $("layoutChooser").hidden = true;
    if (layoutReturnFocus) layoutReturnFocus.focus();
}

function beginSelectedLayout() {
    closeLayoutChooser();
    if (!cameraConnected) {
        $("cameraDialog").showModal();
        return;
    }
    startSession();
}

document.addEventListener("keydown", event => {
    const dialog = $("layoutChooser");
    if (!dialog || dialog.hidden || document.querySelector("dialog[open]")) return;
    if (event.key === "Escape") closeLayoutChooser();
    if (event.key === "Tab") {
        const buttons = Array.from(dialog.querySelectorAll("button"));
        const first = buttons[0], last = buttons[buttons.length - 1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    }
});

async function startSession() {

    if (!cameraConnected) {

        showMessage(
            "Please connect the camera first.",
            "error"
        );


        showBeanError(
            "Connect the camera first!"
        );


        return;

    }


    if (automationRunning) {
        return;
    }


    automationRunning =
        true;


    sessionActive =
        true;


    photoCount =
        0;


    currentGalleryUrl =
        null;


    clearDigitalGallery();


    setBoothPhase(
        "session"
    );


    setSessionUI(
        true
    );


    startButton.disabled =
        true;


    resetPhotoSteps();

    updatePhotoCount();

    hideCollage();


    try {

        const response =
            await fetch(
                "/start-session",
                {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({...styleECaption(), layout: selectedLayout, qr_enabled: $("qrEnabled").checked})
                }
            );


        const data =
            await response.json();


        if (
            !response.ok
            || !data.success
        ) {

            throw new Error(
                data.message
                || "Could not start session."
            );

        }


        showMessage(
            "Get ready..."
        );


        setStatus(
            "Photo session starting..."
        );


        setBeanMessage(poseCount() === 4 ? "Four photos! Get ready!" : "Three photos! Get ready!"
        );


        await sleep(
            1200
        );


        for (
            let number = 1;
            number <= poseCount();
            number++
        ) {

            await captureAutomaticPhoto(
                number
            );


            if (number < poseCount()) {

                showMessage(
                    "Get ready for the next photo..."
                );


                setBeanMessage(number < poseCount() - 1
                        ? "Nice! Try another pose!"
                        : "Great! One last photo!"

                );


                await sleep(
                    1500
                );

            }

        }


        sessionActive =
            false;


        setStatus(
            "Creating collage..."
        );


        showMessage(
            "All photos captured. Creating collage..."
        );


        setBeanMessage("Great shots! I'm making your collage..."
        );


        await createCollageAutomatically();

    }

    catch (error) {

        sessionActive =
            false;


        setSessionUI(
            false
        );


        setBoothPhase(
            "idle"
        );


        showMessage(
            error.message,
            "error"
        );


        setStatus(
            "Session failed"
        );


        showBeanError(
            "Something went wrong during the photo session."
        );

    }

    finally {

        automationRunning =
            false;


        if (cameraConnected) {

            startButton.disabled =
                false;

        }

    }

}


/* ============================================================
   CAPTURE AUTOMATIC PHOTO
============================================================ */

async function captureAutomaticPhoto(
    number
) {

    const step =
        $(`step${number}`);


    if (step) {

        step.classList.add(
            "active"
        );


        step.querySelector(
            "div:last-child"
        ).textContent =
            "Get ready";

    }


    setStatus(
        `Preparing photo ${number}...`
    );


    setBeanMessage(`Photo ${number} - get ready!`
    );


    await runCountdown();


    try {

        const response =
            await fetch(
                "/take-photo",
                {
                    method: "POST"
                }
            );


        const data =
            await response.json();


        if (
            !response.ok
            || !data.success
        ) {

            throw new Error(
                data.message
                || "Capture failed."
            );

        }


        triggerFlash();


        setBeanMessage("Got it! 📸"
        );


        photoCount++;


        updatePhotoCount();


        if (step) {

            step.classList.remove(
                "active"
            );


            step.classList.add(
                "completed"
            );


            step.querySelector(
                "div:last-child"
            ).textContent =
                "Captured";

        }


        await sleep(
            500
        );

    }

    catch (error) {

        if (step) {

            step.classList.remove(
                "active"
            );

        }


        showBeanError(
            "I couldn't take that photo."
        );


        throw error;

    }

}


/* ============================================================
   COUNTDOWN
============================================================ */

async function runCountdown() {

    countdownOverlay.classList.add(
        "visible"
    );


    for (
        const number
        of ["3", "2", "1"]
    ) {

        countdownNumber.textContent =
            number;


        if (beanSpeech) {

            beanSpeech.textContent =

                number === "3"
                    ? "Get ready!"

                : number === "2"
                    ? "Hold that pose!"

                : "Smile!";

        }


        countdownNumber.style.animation =
            "none";


        void countdownNumber.offsetWidth;


        countdownNumber.style.animation =
            "countdownPulse .8s ease-out";


        await sleep(
            1000
        );

    }


    countdownNumber.textContent =
        "📸";


    if (beanSpeech) {

        beanSpeech.textContent =
            "Cheese!";

    }


    await sleep(
        250
    );


    countdownOverlay.classList.remove(
        "visible"
    );

}


/* ============================================================
   CAMERA FLASH
============================================================ */

function triggerFlash() {

    flash.classList.remove(
        "active"
    );


    void flash.offsetWidth;


    flash.classList.add(
        "active"
    );

}


/* ============================================================
   PHOTO COUNT
============================================================ */

function updatePhotoCount() {

    if ($("photoCount")) {

        $("photoCount").textContent =
            `${photoCount} / ${poseCount()}`;

    }

}


/* ============================================================
   RESET PHOTO STEPS
============================================================ */

function resetPhotoSteps() {

    for (
        let number = 1;
        number <= poseCount();
        number++
    ) {

        const step =
            $(`step${number}`);


        if (!step) {
            continue;
        }


        step.classList.remove(
            "active",
            "completed"
        );


        step.querySelector(
            "div:last-child"
        ).textContent =
            "Ready";

    }

}


/* ============================================================
   CLEAR DIGITAL GALLERY
============================================================ */

let pendingGalleryJob = null;

async function waitForGallery(job) {
    pendingGalleryJob = job;
    $("galleryPending").classList.add("visible");
    while (pendingGalleryJob === job) {
        await sleep(500);
        if (pendingGalleryJob !== job) return;
        try {
            const response = await fetch("/gallery-status?job=" + encodeURIComponent(job), {cache: "no-store"});
            const status = await response.json();
            if (pendingGalleryJob !== job) return;
            if (status.pending) continue;
            if (status.available && status.gallery_url) {
                showDigitalGallery(status.gallery_url);
                return;
            }
        } catch (error) {
            if (pendingGalleryJob !== job) return;
            console.warn("Gallery status unavailable", error);
        }
        clearDigitalGallery();
        showDigitalGalleryUnavailable();
        return;
    }
}

function clearDigitalGallery() {
    pendingGalleryJob = null;
    $("galleryPending").classList.remove("visible");

    currentGalleryUrl =
        null;


    if (qrCodeContainer) {

        qrCodeContainer.innerHTML =
            "";

    }


    if (digitalGalleryPanel) {

        digitalGalleryPanel.classList.remove(
            "visible"
        );

    }


    if (digitalGalleryUnavailable) {

        digitalGalleryUnavailable.classList.remove(
            "visible"
        );

    }


    if (galleryLink) {

        galleryLink.href =
            "#";

    }

}


/* ============================================================
   SHOW DIGITAL GALLERY
============================================================ */

function showDigitalGallery(
    galleryUrl
) {

    clearDigitalGallery();


    if (!galleryUrl) {

        showDigitalGalleryUnavailable();

        return;

    }


    currentGalleryUrl =
        galleryUrl;


    if (galleryLink) {

        galleryLink.href =
            galleryUrl;

    }


    if (!qrCodeContainer) {

        return;

    }


    /*
        QRCode comes from qrcodejs loaded
        by index.html.
    */

    if (
        typeof QRCode
        === "undefined"
    ) {

        console.error(
            "QRCode library did not load."
        );


        showDigitalGalleryUnavailable();

        return;

    }


    new QRCode(
        qrCodeContainer,
        {
            text:
                galleryUrl,

            width:
                190,

            height:
                190,

            colorDark:
                "#000000",

            colorLight:
                "#ffffff",

            correctLevel:
                QRCode.CorrectLevel.H
        }
    );


    if (digitalGalleryPanel) {

        digitalGalleryPanel.classList.add(
            "visible"
        );

    }


    if (digitalGalleryUnavailable) {

        digitalGalleryUnavailable.classList.remove(
            "visible"
        );

    }

}


/* ============================================================
   DIGITAL GALLERY UNAVAILABLE
============================================================ */

function showDigitalGalleryUnavailable() {

    currentGalleryUrl =
        null;


    if (digitalGalleryPanel) {

        digitalGalleryPanel.classList.remove(
            "visible"
        );

    }


    if (digitalGalleryUnavailable) {

        digitalGalleryUnavailable.classList.add(
            "visible"
        );

    }

}


/* ============================================================
   AUTOMATIC COLLAGE
============================================================ */

async function createCollageAutomatically() {

    const response =
        await fetch(
            "/make-collage",
            {
                method: "POST"
            }
        );


    const data =
        await response.json();


    if (
        !response.ok
        || !data.success
    ) {

        throw new Error(
            data.message
            || "Could not create collage."
        );

    }


    completedLayout = data.layout || selectedLayout;
    $("printCopies").value = "1";
    $("printQuantityLabel").textContent = completedLayout === "2x6" ? "Strip pairs" : "Copies";
    updatePrintButton();
    document.querySelector(".collage-title").textContent = completedLayout === "style-e" ? "Your Style E Collage" : completedLayout === "2x6" ? "Your Photo Strip" : "Your Photo Booth Collage";
    setBoothPhase(
        "complete"
    );


    setStatus(
        "Collage ready"
    );


    showMessage(
        "Collage created successfully.",
        "success"
    );


    setBeanMessage("Your collage is ready! ✨"
    );


    /*
        Show the locally generated collage.
    */

    collageImage.src =
        "/collage-image?t="
        + Date.now();


    collageImage.style.display =
        "block";


    clearDigitalGallery();
    if (data.qr_enabled !== false) {
        if (data.gallery_job) {
            waitForGallery(data.gallery_job);
        } else if (data.cloud_available && data.gallery_url) {
            showDigitalGallery(data.gallery_url);
        } else {
            showDigitalGalleryUnavailable();
        }
    }


    /*
        Show final result screen.
    */

    collageOverlay.classList.add(
        "visible"
    );


    printButton.style.display =
        "block";


    retakeButton.style.display =
        "block";


    menuButton.style.display =
        "block";


    setSessionUI(
        false
    );

}


/* ============================================================
   HIDE COLLAGE
============================================================ */

function hideCollage() {

    if (collageOverlay) {

        collageOverlay.classList.remove(
            "visible"
        );

    }


    if (collageImage) {

        collageImage.style.display =
            "none";

    }


    if (printButton) {

        printButton.style.display =
            "none";

    }


    clearDigitalGallery();

}


/* ============================================================
   RETAKE SESSION
============================================================ */

async function retakeSession() {

    if (automationRunning) {
        return;
    }


    if (!cameraConnected) {

        hideCollage();


        setBoothPhase(
            "idle"
        );


        showMessage(
            "Camera is not connected.",
            "error"
        );


        return;

    }


    hideCollage();


    photoCount =
        0;


    resetPhotoSteps();


    updatePhotoCount();


    setBeanMessage("Let's try that again!"
    );


    await sleep(
        400
    );


    startSession();

}


/* ============================================================
   RETURN TO MENU
============================================================ */

function returnToMenu() {

    setBoothPhase(
        "idle"
    );


    hideCollage();


    sessionActive =
        false;


    automationRunning =
        false;


    photoCount =
        0;


    resetPhotoSteps();


    updatePhotoCount();


    setSessionUI(
        false
    );


    setStatus(

        cameraConnected
            ? "Camera connected"
            : "Camera disconnected"

    );


    showMessage(

        cameraConnected
            ? "Ready for another photo session."
            : "Connect the camera to begin."

    );


    startButton.disabled =
        !cameraConnected;


    resetBean();

}


/* ============================================================
   PRINT COLLAGE
============================================================ */

function updatePrintButton() {
    const input = $("printCopies");
    const copies = input.valueAsNumber;
    printButton.disabled = input.disabled || !input.validity.valid;
    if (!input.validity.valid) {
        printButton.textContent = "Print";
    } else if (completedLayout === "2x6") {
        printButton.textContent = `Print ${copies * 2} strips`;
    } else {
        printButton.textContent = copies === 1 ? "Print collage" : `Print ${copies} copies`;
    }
}

async function printCollage() {
    const input = $("printCopies");
    if (input.disabled || !input.reportValidity()) return;

    const copies = input.valueAsNumber;
    input.disabled = true;
    printButton.disabled = true;
    showMessage("Sending to printer...");
    try {
        const response = await fetch("/print-collage", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({copies})
        });
        const data = await response.json();
        if (!response.ok || !data.success) {
            throw new Error(data.message || "Print failed.");
        }
        showMessage(data.message, "success");
        setStatus("Print queued");
        setBeanMessage(data.message);
    } catch (error) {
        showMessage(error.message, "error");
        showBeanError(error.message);
    } finally {
        input.disabled = false;
        updatePrintButton();
    }
}


/* ============================================================
   PAGE INITIALIZATION
============================================================ */

document.addEventListener(
    "DOMContentLoaded",
    () => {

        statusElement =
            $("status");


        statusDot =
            $("statusDot");


        messageElement =
            $("message");


        startButton =
            $("startSessionButton");


        countdownOverlay =
            $("countdownOverlay");


        countdownNumber =
            $("countdownNumber");


        flash =
            $("flash");


        collageOverlay =
            $("collagePreviewOverlay");


        collageImage =
            $("collageImage");


        printButton =
            $("printButton");


        retakeButton =
            $("retakeButton");


        menuButton =
            $("menuButton");


        beanSpeech =
            $("beanSpeech");


        digitalGalleryPanel =
            $("digitalGalleryPanel");


        digitalGalleryUnavailable =
            $("digitalGalleryUnavailable");


        qrCodeContainer =
            $("qrCodeContainer");


        galleryLink =
            $("galleryLink");


        galleryReadyMessage =
            $("galleryReadyMessage");


        setSessionUI(
            false
        );


        setBoothPhase(
            "idle",
            false
        );


        startButton.disabled =
            true;


        setConnectionIndicator(
            false
        );


        setStatus(
            "Camera disconnected"
        );


        $("qrEnabled").checked = false;
        $("cameraQR").checked = false;
        for (const toggle of [$("cameraQR"), $("qrEnabled")]) {
            toggle.onchange = () => {
                $("cameraQR").checked = $("qrEnabled").checked = toggle.checked;
                $("qrState").textContent = toggle.checked ? "on" : "off";
            };
        }
        chooseLayout(selectedLayout);
        clearDigitalGallery();


        resetBean();

    }
);
