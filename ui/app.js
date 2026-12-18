"use strict";
const $ = selector => document.querySelector(selector);
const icons = {
  upload: "M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5",
  chat: "M20 11a8 8 0 0 1-8 8H4l1.5-4A8 8 0 1 1 20 11Z M8 10h8 M8 13h5",
  image: "M5 3h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2V5q0-2 2-2Z M3 17l6-6 4 4 3-3 5 5 M15 7a1 1 0 1 0 2 0 1 1 0 0 0-2 0",
  cube: "M12 2 21 7v10l-9 5-9-5V7Z M3 7l9 5 9-5 M12 12v10 M7.5 4.5l9 5",
  settings: "M4 6h6m4 0h6M4 12h10m4 0h2M4 18h2m4 0h10 M10 6a2 2 0 1 0 4 0 2 2 0 0 0-4 0 M14 12a2 2 0 1 0 4 0 2 2 0 0 0-4 0 M6 18a2 2 0 1 0 4 0 2 2 0 0 0-4 0",
  arrow: "M12 20V4 M5 11l7-7 7 7",
  down: "M6 9l6 6 6-6",
  plus: "M4 12h16M12 4v16",
  x: "M6 6l12 12 M6 18 18 6",
  lock: "M6 10h12q2 0 2 2v7q0 2-2 2H6q-2 0-2-2v-7q0-2 2-2Z M7 10V7a5 5 0 0 1 10 0v3 M12 14v3",
  external: "M6 18 18 6 M7 6h11v11",
  code: "M7 7l-5 5 5 5 M17 7l5 5-5 5 M14 4l-4 16",
  copy: "M9 9h12v12H9z M15 6V3H3v12h3",
  check: "M4 12l5 5L20 6",
  idea: "M9 17c0-4-4-4-4-9a7 7 0 0 1 14 0c0 5-4 5-4 9Z M10 21h4",
  pen: "m4 15 12-12q1-1 2 0l3 3q1 1 0 2L9 20l-6 1Z M14 5l5 5",
  book: "M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14",
  download: "M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5",
};
function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const path = document.createElementNS(svg.namespaceURI, "path");
  svg.setAttribute("viewBox","0 0 24 24");
  svg.setAttribute("aria-hidden","true");
  path.setAttribute("d", icons[name]);
  svg.append(path);
  return svg;
}
document.querySelectorAll("[data-icon]").forEach(el => el.replaceWith(icon(el.dataset.icon)));

const examples = {
  chat: [
    ["idea","Brainstorm","Give me five creative ideas for a weekend project."],
    ["pen","Write","Write a short story about a lighthouse keeper who finds a message in a bottle."],
    ["code","Code","Write a Python function that checks whether a word is a palindrome."],
    ["book","Explain","Explain how rainbows form in simple terms."],
  ],
  image: [
    ["image","Landscape","A blue alpine lake at sunrise, towering pine trees, glowing mist, landscape photography"],
    ["pen","Illustration","A tiny bookstore inside a giant oak tree, charming watercolor illustration"],
    ["cube","3D art","Isometric miniature floating island with a windmill, pastel clay, soft studio lighting"],
  ],
};
const histories = {chat: [], image: []};
const drafts = {chat: "", image: ""};
const input = $("#prompt");
const dialog = $("dialog");
let mode = "chat";
let busy = false;
let jobId;
let cancelled = false;
let config = readConfig();
let presets = {};
let startedAt = 0;
let timer;

function showPreset(reset) {
  const preset = presets[$("#preset").value];
  if (!preset) return;
  $("#steps").min = preset.min_steps;
  $("#steps").max = preset.max_steps;
  $("#preset-note").textContent = preset.description;
  if (reset) {
    $("#steps").value = preset.steps;
    $("#resolution").value = preset.size;
  }
}
$("#preset").onchange = () => showPreset(true);

async function loadPresets() {
  const data = await request("/api/image-presets");
  presets = data.presets;
  $("#preset").replaceChildren(...Object.entries(presets).map(
    ([id, preset]) => new Option(preset.name, id)
  ));
  $("#preset").value = data.default;
  showPreset(true);
  config.preset = data.default;
  config.resolution = presets[data.default].size;
  config.steps = String(presets[data.default].steps);
  updateLayout();
}
let source = null;
let connected = false;

function setSource(file) {
  selection.reset();
  if (source) URL.revokeObjectURL($("#preview").src);
  source = file;
  $("#file").value = "";
  $("#reference").hidden = !file || mode !== "image";
  $("#upload span").textContent = file ? "Replace image" : "Upload image";
  if (file) {
    $("#preview").src = URL.createObjectURL(file);
    input.placeholder = "Describe your changes and the final scene…";
  } else {
    $("#preview").removeAttribute("src");
    input.placeholder = "Describe the image you want to create…";
  }
  $("#error").hidden = true;
  updateLayout();
}
function updateLayout() {
  const editing = mode === "image" && !!source;
  const name = mode === "image" ? presets[config.preset]?.name || "Loading presets…" : $("#chat-options legend").textContent;
  $("#model span").textContent = name;
  $("#title").textContent = name;
  const results = histories[mode].length > 0;
  $("main").classList.toggle("editing", editing);
  $("#intro").hidden = $("#suggestions").hidden = results || editing;
  $("#reference").hidden = !editing || busy;
  $("#size").textContent = editing ? "Original" : config.resolution.replace("x"," × ");
  $("#size").title = editing ? "Output retains the source dimensions. Adjust working size in settings." : "Image size";
}
$("#upload").onclick = () => $("#file").click();
$("#remove").onclick = () => setSource(null);
$("#strength").oninput = event => $("#amount").value = event.target.value + "%";
$("#file").onchange = () => {
  const file = $("#file").files[0];
  if (!file) return;
  if (file.size > 8 * 1024 * 1024 || !["image/png","image/jpeg","image/webp"].includes(file.type)) {
    $("#error").textContent = "Choose a PNG, JPEG or WebP up to 8 MiB.";
    $("#error").hidden = false;
    $("#file").value = "";
    return;
  }
  setSource(file);
  input.focus();
};

function readConfig() {
  return Object.fromEntries([...$("#options").querySelectorAll("input,select")].map(el => [el.id, el.value]));
}
function resize() {
  input.style.height = "auto";
  input.style.height = input.scrollHeight + "px";
}
function settings() {
  for (const [id,value] of Object.entries(config)) $("#"+id).value = value;
  showPreset(false);
  for (const name of ["chat","image"]) {
    const group = $("#"+name+"-options");
    group.hidden = group.disabled = mode !== name;
  }
  dialog.showModal();
}
$("#settings").onclick = $("#model").onclick = $("#size").onclick = settings;
$("#close").onclick = () => dialog.close();
$("#options").onsubmit = () => {
  config = readConfig();
  updateLayout();
};

function change(next) {
  drafts[mode] = input.value;
  mode = next;
  const image = mode === "image";
  input.maxLength = image ? 600 : 6000;
  input.value = drafts[mode];
  input.placeholder = image ? "Describe the image you want to create…" : "Ask anything…";
  $("#error").hidden = true;
  $("#chat").setAttribute("aria-pressed", !image);
  $("#image").setAttribute("aria-pressed", image);
  $("h1").textContent = image ? "What do you imagine?" : "What’s on your mind?";
  $("#clear span").textContent = image ? "Clear images" : "New chat";
  $("#size").hidden = !image;
  $("#upload").hidden = !image;
  $("#reference").hidden = !image || !source;
  if (image && source) input.placeholder = "Describe your changes and the final scene…";
  $("#size").textContent = config.resolution.replace("x"," × ");
  $("#suggestions").replaceChildren();
  for (const [name,label,text] of examples[mode]) {
    const chip = document.createElement("button");
    chip.append(icon(name), label);
    chip.onclick = () => { input.value = text; input.focus(); resize(); };
    $("#suggestions").append(chip);
  }
  resize();
  render();
}
$("#chat").onclick = () => change("chat");
$("#image").onclick = () => change("image");
$("#clear").onclick = () => {
  if (mode === "image") setSource(null);
  for (const item of histories[mode]) if (item.url) URL.revokeObjectURL(item.url);
  histories[mode] = [];
  input.value = "";
  change(mode);
};

function render() {
  const records = histories[mode];
  const active = records.length > 0;
  $("main").classList.toggle("active",active);
  $("#results").hidden = !active;
  updateLayout();
  $("#thread").replaceChildren();
  for (const item of records) {
    const row = document.createElement("div");
    row.className = item.role;
    if (item.url) {
      const img = new Image();
      img.src = item.url;
      img.alt = item.prompt;
      img.onload = () => row.scrollIntoView({block:"nearest"});
      const a = document.createElement("a");
      a.href = item.url;
      a.download = "pocket-" + item.seed + ".png";
      a.append(icon("download"), "Download PNG · Seed " + item.seed);
      const edit = document.createElement("button");
      edit.append(icon("pen"), "Edit image");
      edit.onclick = async () => {
        const blob = await fetch(item.url).then(r => r.blob());
        setSource(new File([blob],"source.png",{type:"image/png"}));
        input.focus();
        input.scrollIntoView({block:"center"});
      };
      edit.disabled = busy;
      const actions = document.createElement("div");
      actions.className = "image-actions";
      actions.append(a,edit);
      const caption = document.createElement("small");
      caption.textContent = item.caption;
      row.append(img, caption, actions);
    } else if (item.role === "assistant") {
      row.append(renderReply(item));
    } else {
      row.textContent = item.content;
    }
    $("#thread").append(row);
  }
  clearInterval(timer);
  if (busy) {
    const pending = document.createElement("div");
    pending.className = "pending";
    pending.textContent = mode === "chat" ? "Thinking…" : "Rendering on CPU…";
    if (mode === "image") {
      timer = setInterval(() => {
        const seconds = Math.floor((performance.now() - startedAt)/1000);
        pending.textContent = "Rendering on CPU · " + seconds + "s";
      }, 1000);
    }
    $("#thread").append(pending);
  }
  document.querySelectorAll("header button,#controls button:not(#send),#clear").forEach(el => el.disabled = busy);
  input.disabled = busy;
  $("#strength").disabled = busy;
  const canStop = busy && mode === "image";
  $("#send").disabled = busy && !canStop;
  $("#send").setAttribute("aria-label", canStop ? "Cancel generation" : "Send");
  $("#send").replaceChildren(icon(canStop ? "x" : "arrow"));
  if (active) window.scrollTo(0, document.body.scrollHeight);
}

async function request(path, method="GET", data) {
  const headers = {};
  if (config.key) headers.Authorization = "Bearer " + config.key;
  const multipart = data instanceof FormData;
  if (data && !multipart) headers["Content-Type"] = "application/json";
  const res = await fetch(path, {method, headers, body:multipart ? data : JSON.stringify(data)});
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    const detail = error.detail;
    throw Error(typeof detail === "string" ? detail : detail?.[0]?.msg || "Request failed ("+res.status+").");
  }
  if (res.status === 204) return;
  return path.startsWith("/api/images/") ? res.blob() : res.json();
}

async function generate(prompt) {
  if (!presets[config.preset]) await loadPresets();
  const options = {model:config.preset, prompt, size:config.resolution, steps:+config.steps};
  if (config.seed) options.seed = +config.seed;
  let job;
  if (source) {
    const form = new FormData();
    options.steps = Math.max(2, options.steps);
    for (const [key,value] of Object.entries(options)) form.append(key,value);
    form.append("strength", +$("#strength").value / 100);
    form.append("image", source);
    await selection.append(form);
    job = await request("/api/edits", "POST", form);
  } else job = await request("/api/jobs", "POST", options);
  jobId = job.id;
  try {
    while (!cancelled) {
      await new Promise(resolve => setTimeout(resolve, 1200));
      if (cancelled) break;
      const state = await request("/api/jobs/" + jobId);
      if (state.status === "failed") throw Error(state.error);
      if (state.status === "completed") {
        const png = await request("/api/images/" + jobId);
        const seconds = ((performance.now() - startedAt)/1000).toFixed(1);
        const caption = [presets[options.model].name, options.size, options.steps+" steps", seconds+"s"].join(" · ");
        if (!cancelled) return {role:"assistant",prompt,caption,seed:state.seed,url:URL.createObjectURL(png)};
      }
    }
  } finally {
    await request("/api/jobs/"+jobId,"DELETE").catch(() => {});
    jobId = null;
  }
}

$("#composer").onsubmit = async event => {
  event.preventDefault();
  if (busy) {
    if (mode === "image") {
      cancelled = true;
      $("#send").disabled = true;
    }
    return;
  }
  const content = input.value.trim();
  if (!content) return;
  if (!connected) {
    await health();
    if (!connected || busy) return;
  }
  const records = histories[mode];
  records.push({role:"user",content});
  startedAt = performance.now();
  busy = true;
  cancelled = false;
  input.value = "";
  resize();
  $("#error").hidden = true;
  render();
  try {
    if (mode === "chat") {
      const messages = records.slice(-15);
      while (messages.length > 1 && messages.reduce((n,m)=>n+m.content.length,0)>9000) messages.splice(0,2);
      messages.unshift({role:"system", content:"When writing code, use Markdown fenced code blocks with the language name. Use backticks for inline code."});
      const reply = await request("/v1/chat/completions","POST",{
        messages,temperature:+config.temperature,max_tokens:+config.tokens,
      });
      records.push({role:"assistant",content:reply.choices[0].message.content});
    } else {
      const result = await generate(content);
      if (!result) throw Error("Generation cancelled.");
      records.push(result);
      setSource(null);
    }
  } catch (error) {
    records.pop();
    input.value = content;
    $("#error").textContent = error.message;
    $("#error").hidden = false;
  } finally {
    busy = false;
    render();
    resize();
    input.focus({preventScroll:true});
  }
};
input.oninput = resize;
input.onkeydown = event => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    $("#composer").requestSubmit();
  }
};
async function health() {
  const state = await fetch("/health",{cache:"no-store"}).then(r=>r.json()).catch(()=>null);
  connected = typeof state?.ready === "boolean";
  const chatLabel = $("#chat-options legend");
  if (state?.chat_model?.label && state.chat_model.label !== chatLabel.textContent) {
    chatLabel.textContent = state.chat_model.label;
    if (mode === "chat") updateLayout();
  }
  if (!connected && ["localhost","127.0.0.1","[::1]"].includes(location.hostname)
      && location.port !== "8000") {
    location.replace("http://127.0.0.1:8000/");
    return;
  }
  $("#offline").hidden = connected;
  $("#status").classList.toggle("ready",!!state?.ready);
  $("#status span").textContent = !state ? "Offline" : !state.ready ? "Starting" : state.busy ? "Working" : "Online";
}
change("chat");
loadPresets().catch(() => { $("#preset-note").textContent = "Could not load presets. Reconnect and refresh."; });
health();
setInterval(health,15000);
