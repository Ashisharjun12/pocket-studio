"use strict";

// Keep rendered nodes out of the raw conversation sent to the API.
const replyViews = new WeakMap();

function renderReply(message) {
  if (replyViews.has(message)) return replyViews.get(message);
  const view = document.createElement("div");
  view.className = "reply";
  const lines = message.content.replace(/\r\n?/g, "\n").split("\n");
  let start = 0;
  for (let i = 0; i < lines.length; i++) {
    const opening = lines[i].match(/^[ \t]*(`{3,}|~{3,})[ \t]*([^\s`~]*)[^\n]*$/);
    if (!opening) continue;
    appendProse(view, lines.slice(start, i));
    const fence = opening[1];
    const closing = new RegExp("^[ \\t]*" + fence[0] + "{" + fence.length + ",}[ \\t]*$");
    start = ++i;
    // A token limit can cut off the closing fence.
    while (i < lines.length && !closing.test(lines[i])) i++;
    view.append(codeBlock(lines.slice(start, i).join("\n"), opening[2]));
    start = i + 1;
  }
  appendProse(view, lines.slice(start));
  replyViews.set(message, view);
  return view;
}

function appendProse(view, lines) {
  const text = lines.join("\n").replace(/^\n+|\n+$/g, "");
  if (!text) return;
  const paragraph = document.createElement("div");
  let offset = 0;
  for (const match of text.matchAll(/`([^`\n]+)`/g)) {
    const inline = document.createElement("code");
    inline.textContent = match[1];
    paragraph.append(text.slice(offset, match.index), inline);
    offset = match.index + match[0].length;
  }
  paragraph.append(text.slice(offset));
  view.append(paragraph);
}

function codeBlock(source, info) {
  const block = document.createElement("figure");
  block.className = "code-block";
  const caption = document.createElement("figcaption");
  const label = document.createElement("span");
  const pre = document.createElement("pre");
  const code = document.createElement("code");
  code.textContent = source;
  pre.append(code);
  pre.tabIndex = 0;
  const lang = info.toLowerCase().replace(/^language-/, "");
  const highlighter = window.hljs;
  const grammar = highlighter?.getLanguage(lang);
  if (highlighter && (!lang || grammar)) {
    if (grammar) code.className = "language-" + lang;
    highlighter.highlightElement(code);
  }
  const name = grammar?.name || highlighter?.getLanguage(code.result?.language || "")?.name;
  label.textContent = lang === "html" ? "HTML" : name || info || "Code";
  caption.append(label, copyButton(code, source));
  block.append(caption, pre);
  return block;
}

function copyButton(code, source) {
  const button = document.createElement("button");
  button.type = "button";
  button.setAttribute("aria-live", "polite");
  const reset = () => button.replaceChildren(icon("copy"), "Copy code");
  reset();
  let timer;
  button.onclick = async () => {
    clearTimeout(timer);
    try {
      await navigator.clipboard.writeText(source);
      button.replaceChildren(icon("check"), "Copied!");
    } catch {
      // In browsers without clipboard access, leave the snippet selected for manual copy.
      window.getSelection().selectAllChildren(code);
      button.textContent = "Copy manually";
    }
    timer = setTimeout(reset, 2000);
  };
  return button;
}
