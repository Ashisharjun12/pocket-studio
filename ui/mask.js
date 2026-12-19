// The preview is scaled with CSS. Strokes are recorded in oriented source pixels.
const selection = (() => {
  const get = id => document.getElementById(id);
  const canvas = get("mask");
  const image = get("preview");
  const ctx = canvas.getContext("2d");
  let whole = false;
  let erase = false;
  let active = null;
  let ready = false;

  function scope(all) {
    whole = all;
    canvas.hidden = all;
    get("brush-tools").hidden = all;
    get("area").setAttribute("aria-pressed", !all);
    get("whole").setAttribute("aria-pressed", all);
    get("guide").textContent = all
      ? "Any unprotected area can change. Detection may miss faces."
      : "Brush over what should change. Only the blue area can change.";
    get("amount").value = all ? "40%" : "55%";
    get("strength").value = all ? 40 : 55;
  }

  function tool(remove) {
    erase = remove;
    get("draw").setAttribute("aria-pressed", !erase);
    get("erase").setAttribute("aria-pressed", erase);
  }

  function reset() {
    ready = false;
    active = null;
    canvas.width = canvas.height = 1;
    scope(false);
    tool(false);
    get("faces").checked = true;
  }

  image.onload = () => {
    if (image.naturalWidth * image.naturalHeight > 16000000) {
      get("guide").textContent = "Choose a photo up to 16 megapixels.";
      return;
    }
    canvas.width = image.naturalWidth;
    canvas.height = image.naturalHeight;
    ready = true;
  };
  get("whole").onclick = () => scope(true);
  get("area").onclick = () => scope(false);
  get("seam").onclick = () => {
    if (!ready) return;
    scope(false);
    tool(false);
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.globalCompositeOperation = "source-over";
    ctx.fillStyle = "#479fff";
    ctx.fillRect(canvas.width * 0.42, 0, canvas.width * 0.16, canvas.height);
  };
  get("draw").onclick = () => tool(false);
  get("erase").onclick = () => tool(true);
  get("reset-mask").onclick = () => ctx.clearRect(0, 0, canvas.width, canvas.height);

  function paint(event) {
    const rect = canvas.getBoundingClientRect();
    const scale = canvas.width / rect.width;
    const x = (event.clientX - rect.left) * scale;
    const y = (event.clientY - rect.top) * canvas.height / rect.height;
    ctx.globalCompositeOperation = erase ? "destination-out" : "source-over";
    ctx.strokeStyle = "#479fff";
    ctx.lineCap = "round";
    ctx.lineWidth = get("brush").value * scale;
    ctx.beginPath();
    ctx.moveTo(active.x ?? x, active.y ?? y);
    ctx.lineTo(x, y);
    ctx.stroke();
    active.x = x;
    active.y = y;
  }
  canvas.onpointerdown = event => {
    if (!ready || active || get("prompt").disabled) return;
    active = {id:event.pointerId};
    canvas.setPointerCapture(event.pointerId);
    paint(event);
  };
  canvas.onpointermove = event => {
    if (active?.id === event.pointerId) paint(event);
  };
  canvas.onlostpointercapture = () => { active = null; };

  async function append(form) {
    if (!ready) throw Error("Choose a valid photo up to 16 megapixels.");
    form.append("protect_faces", get("faces").checked);
    if (whole) return;
    const out = document.createElement("canvas");
    out.width = canvas.width;
    out.height = canvas.height;
    const binary = out.getContext("2d");
    binary.drawImage(canvas, 0, 0);
    binary.globalCompositeOperation = "source-in";
    binary.fillStyle = "white";
    binary.fillRect(0, 0, out.width, out.height);
    binary.globalCompositeOperation = "destination-over";
    binary.fillStyle = "black";
    binary.fillRect(0, 0, out.width, out.height);
    const file = await new Promise(resolve => out.toBlob(resolve, "image/png"));
    if (!file) throw Error("Could not create the selection. Try a smaller photo.");
    form.append("mask", file, "mask.png");
  }
  return { reset, append, scope };
})();
