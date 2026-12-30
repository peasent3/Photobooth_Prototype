(() => {
    const key = 'stillmotion.badge.v1';
    const defaults = {title:'Star ng Pasko', host:'FOCUS', symbol:'✦'};
    let current = defaults;
    try {
        const data = JSON.parse(localStorage.getItem(key));
        if (data && typeof data.title === 'string' && data.title.trim() && typeof data.host === 'string') current = data;
    } catch {}
    const dialog = document.createElement('dialog');
    dialog.id = 'badgeEditor';
    dialog.setAttribute('aria-labelledby','badgeHeading');
    dialog.innerHTML = `<form>
        <h2 id="badgeHeading">Edit event badge</h2>
        <div class="badgeProof"><div class="eventCard"></div></div>
        <label>Event name<input name="eventTitle" maxlength="40" required pattern=".*\\S.*" autocomplete="off"></label>
        <label>Host or date (optional)<input name="organizer" maxlength="30" autocomplete="off"></label>
        <label>Symbol<select name="symbol"><option>✦</option><option>♥</option><option>★</option><option>❄</option><option value="">None</option></select></label>
        <p>Saved in this browser. Print artwork stays in Design Studio.</p>
        <div><button type="button">Cancel</button><button type="submit">Save badge</button></div>
    </form>`;
    document.body.append(dialog);
    const form = dialog.querySelector('form');
    const fields = form.elements;
    const badge = document.querySelector('#eventBadge');
    const values = () => ({title:fields.eventTitle.value.trim(),host:fields.organizer.value.trim(),symbol:fields.symbol.value});
    function render(node,data) {
        node.replaceChildren();
        for (const [tag,value] of [['span',data.symbol],['b',data.title],['em',data.host]]) {
            if (!value) continue;
            const el = document.createElement(tag);
            el.textContent = value;
            node.append(el);
        }
        node.classList.toggle('longBadge',data.title.length>18 || data.host.length>14);
    }
    const preview = () => render(dialog.querySelector('.eventCard'),values());
    function apply() {
        render(badge,current);
        badge.setAttribute('aria-label','Edit event badge, '+current.title);
        document.querySelectorAll('.collage strong').forEach(node=>render(node,current));
    }
    function edit() {
        fields.eventTitle.value = current.title;
        fields.organizer.value = current.host;
        fields.symbol.value = current.symbol;
        preview();
        dialog.showModal();
        fields.eventTitle.select();
    }
    badge.onclick = edit;
    document.querySelectorAll('[data-edit-badge]').forEach(el=>el.onclick=edit);
    form.oninput = preview;
    form.querySelector('button').onclick = () => dialog.close();
    form.onsubmit = event => {
        event.preventDefault();
        current = values();
        apply();
        dialog.close();
        try { localStorage.setItem(key,JSON.stringify(current)); }
        catch { alert('Badge changed for this tab. Browser storage is unavailable.'); }
    };
    document.addEventListener('badge-preview',apply);
    apply();
})();
