(() => {
  const $ = name => document.getElementById("pick-" + name);
  let rows, presets, loading = false, saving = false, version = 0;
  const chosen = new Set();
  const note = text => { $("note").textContent = text; };
  const size = n => n == null ? "Unavailable" : n >= 1e9 ?
    (n / 1e9).toFixed(2) + " GB" : Math.max(0.01, n / 1e6).toFixed(2) + " MB";
  const visible = r => (!$("only").checked || chosen.has(r.id)) &&
    [r.name,r.folder,r.source].join(" ").toLowerCase().includes($("search").value.trim().toLowerCase());
  function totals() {
    const selected = rows.filter(r => chosen.has(r.id));
    $("total").textContent = selected.length + " of " + rows.length + " files selected · " +
      size(selected.reduce((sum,r) => sum + (r.size || 0),0));
    const partial = Object.entries(presets).filter(([title,ids]) =>
      ids.some(id => chosen.has(id)) && !ids.every(id => chosen.has(id)) && title === $("flow").value);
    $("warning").textContent = partial.length ? "Some files for this workflow are missing from your selection." : "";
    $("save").disabled = saving || (!selected.length && !version);
    $("save").textContent = selected.length ? "Save migration selection" : "Clear saved list";
  }
  function changed() { version++; note("Unsaved changes"); totals(); }
  function render() {
    const list = $("files");
    list.replaceChildren();
    let folder;
    for (const r of rows.filter(visible)) {
      if (folder !== r.folder) {
        folder = r.folder;
        const h = document.createElement("h3");
        h.textContent = folder.replaceAll("_"," ");
        list.append(h);
      }
      const label = document.createElement("label"), box = document.createElement("input");
      const name = document.createElement("span"), bytes = document.createElement("span");
      box.type = "checkbox"; box.checked = chosen.has(r.id); box.disabled = !r.size;
      box.onchange = () => {
        box.checked ? chosen.add(r.id) : chosen.delete(r.id);
        changed();
        if ($("only").checked) render();
      };
      name.textContent = r.name; label.title = r.source;
      bytes.className = "pick-size"; bytes.textContent = size(r.size);
      label.append(box,name,bytes); list.append(label);
    }
    if (!list.childElementCount) list.textContent = "No matching files";
    totals();
  }
  async function api(opts) {
    const response = await fetch("/migration-models", {cache:"no-store", ...opts});
    const result = await response.json();
    if (!response.ok) throw Error(result.error || result.detail || "Could not access the selection.");
    return result;
  }
  document.getElementById("migration").ontoggle = async function() {
    if (!this.open || rows || loading) return;
    loading = true; note("Reading model sizes…");
    try {
      const data = await api();
      rows = data.models.sort((a,b) => a.folder.localeCompare(b.folder) || a.name.localeCompare(b.name));
      presets = data.workflows;
      for (const title of Object.keys(presets)) $("flow").add(new Option(title,title));
      for (const r of rows) if (r.size && data.saved.includes(r.id)) chosen.add(r.id);
      note(data.saved.length !== chosen.size ? "Some saved models changed or are unavailable. Review before saving." :
        chosen.size ? "Saved list loaded." : "Choose a workflow or select individual files.");
      $("ui").hidden = false; render();
    } catch (err) { note(err.message + " Close and reopen to retry."); }
    finally { loading = false; }
  };
  $("search").oninput = $("only").onchange = render;
  $("flow").onchange = totals;
  $("add").onclick = () => {
    const ids = presets[$("flow").value] || [];
    for (const r of rows) if (ids.includes(r.id) && r.size) chosen.add(r.id);
    $("search").value = ""; $("only").checked = false; changed(); render();
    if (ids.some(id => !chosen.has(id))) note("This workflow has unavailable files.");
  };
  $("all").onclick = () => { for (const r of rows.filter(visible)) if (r.size) chosen.add(r.id); changed(); render(); };
  $("none").onclick = () => { chosen.clear(); $("only").checked = false; changed(); render(); };
  $("save").onclick = async () => {
    const current = version;
    saving = true; totals(); note("Saving…");
    try {
      const result = await api({method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({ids:[...chosen]})});
      if (version === current) {
        note(result.count ? "Saved " + result.count + " files for the next migration." : "Saved list cleared.");
        if (!result.count) version = 0;
      }
    } catch (err) { note(err.message); }
    finally { saving = false; totals(); }
  };
})();
