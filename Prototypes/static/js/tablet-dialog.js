const settingsLink = document.querySelector('#cameraDialog a[href="/tablet"]');
const studio = document.querySelector("header .design-link");

const actions = document.createElement("div");
actions.className = "booth-tools";
studio.before(actions);
const connect = document.createElement("button");
connect.type = "button";
connect.className = "design-link";
connect.setAttribute("aria-haspopup", "dialog");
connect.innerHTML = `<svg width="18" height="18" viewBox="0 0 18 18" fill="none"
  stroke="currentColor" stroke-width="2" aria-hidden="true">
  <path d="M2 2h5v5H2zM11 2h5v5h-5zM2 11h5v5H2zM10 11h3v3h3M10 16h2M16 10v2"/>
</svg> Connect tablet`;
actions.append(connect, studio);

const dialog = document.createElement("dialog");
dialog.id = "tabletDialog";
dialog.setAttribute("aria-label", "Connect tablet");
dialog.innerHTML = `
    <button type="button" aria-label="Close pairing window" autofocus>×</button>
    <form method="post" action="/tablet" target="tabletPairing"></form>
    <iframe name="tabletPairing" title="Scan to connect a tablet"></iframe>`;
document.body.append(dialog);
const frame = dialog.querySelector("iframe");
const close = () => dialog.close();
dialog.querySelector("button").onclick = close;
dialog.addEventListener("close", () => {
    // Stop the pairing page's status timer while the dialog is closed.
    frame.src = "about:blank";
});
frame.addEventListener("load", () => {
    const page = frame.contentDocument;
    const back = page?.querySelector('a[href="/"]');
    if (!back) return;
    back.onclick = event => {
        event.preventDefault();
        close();
    };
    page.addEventListener("keydown", event => {
        if (event.key === "Escape") close();
    });
});

function openPairing(event) {
    event.preventDefault();
    settingsLink.closest("dialog").close();
    dialog.showModal();
    dialog.querySelector("form").submit();
}
connect.onclick = openPairing;
settingsLink.onclick = openPairing;
