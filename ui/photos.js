"use strict";

// Both the preview and the edit use the same two files and composition settings.
function createPhotoEditor() {
  let first = null;
  let second = null;
  let previewUrl = null;
  let pending = null;
  const layout = $("#layout");
  const preview = $("#preview");
  const download = $("#save-pair");

  function append(form) {
    form.append("image", first);
    if (!second) return;
    form.append("image2", second);
    form.append("layout", layout.value);
    if (layout.value !== "side_by_side") form.append("opacity", $("#opacity").value);
    if (layout.value === "overlay") {
      const [x, y] = $("#position").value.split(",");
      form.append("x", x);
      form.append("y", y);
      form.append("scale", $("#scale").value);
    }
  }

  function previewFile(file) {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = file ? URL.createObjectURL(file) : null;
    if (previewUrl) preview.src = previewUrl;
    else preview.removeAttribute("src");
  }

  function error(message) {
    $("#error").textContent = message;
    $("#error").hidden = false;
  }

  async function refresh() {
    pending?.abort();
    pending = null;
    selection.reset();
    $("#error").hidden = true;
    $("#seam").hidden = true;
    download.hidden = true;
    download.removeAttribute("href");
    $("#pair").hidden = !second;
    $("#edit-title").textContent = second ? "Combine photos" : "Edit photo";
    $("#add-photo span").textContent = second ? "Replace second" : "Add image";
    $("#upload span").textContent = first ? "Replace images" : "Upload images";
    $("#position-field").hidden = $("#scale-field").hidden = layout.value !== "overlay";
    $("#opacity-field").hidden = layout.value === "side_by_side";
    updateLayout();
    if (!second) {
      previewFile(first);
      return;
    }

    $("#first-name").textContent = first.name;
    $("#second-name").textContent = second.name;
    $("#pair-note").textContent = "Combining photos…";
    selection.scope(true);
    const controller = new AbortController();
    pending = controller;
    const form = new FormData();
    append(form);
    try {
      const blob = await request("/api/images/combine", "POST", form, controller.signal);
      if (controller.signal.aborted) return;
      previewFile(blob);
      await preview.decode();
      if (controller.signal.aborted) return;
      download.href = previewUrl;
      download.hidden = false;
      $("#seam").hidden = layout.value !== "side_by_side";
      $("#pair-note").textContent = "Save this preview or describe your edit below.";
    } catch (err) {
      if (controller.signal.aborted) return;
      previewFile(first);
      $("#pair-note").textContent = "Showing only the first image.";
      error(err.message);
    } finally {
      if (pending === controller) pending = null;
    }
  }

  function set(base, layer = null) {
    first = base;
    second = layer;
    layout.value = "side_by_side";
    $("#position").value = "50,50";
    $("#scale").value = 50;
    $("#scale-value").value = "50%";
    refresh();
  }

  function choose(field, add) {
    const files = Array.from(field.files);
    field.value = "";
    if (!files.length) return;
    if (files.length > 2) return error("Choose up to two images.");
    if (files.some(file => file.size > 8 * 1024 * 1024 ||
        !["image/png","image/jpeg","image/webp"].includes(file.type))) {
      return error("Choose PNG, JPEG or WebP images up to 8 MiB each.");
    }
    if (add) set(first, files[0]);
    else set(files[0], files[1]);
  }

  $("#upload").onclick = () => $("#file").click();
  $("#file").onchange = event => choose(event.target, false);
  $("#add-photo").onclick = () => $("#second-file").click();
  $("#second-file").onchange = event => choose(event.target, true);
  $("#remove").onclick = () => set(null);
  $("#remove-second").onclick = () => set(first);
  $("#swap").onclick = () => {
    [first, second] = [second, first];
    refresh();
  };
  layout.onchange = () => {
    $("#opacity").value = layout.value === "overlay" ? 100 : 50;
    $("#opacity-value").value = $("#opacity").value + "%";
    refresh();
  };
  $("#position").onchange = refresh;
  for (const name of ["scale", "opacity"]) {
    const slider = $("#" + name);
    slider.oninput = () => $("#" + name + "-value").value = slider.value + "%";
    slider.onchange = refresh;
  }

  return {
    set, append,
    get active() { return !!first; },
    get paired() { return !!second; },
    get ready() { return !second || (!pending && !download.hidden); }
  };
}
