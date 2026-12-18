"use strict";

// Keep rendered nodes out of the raw conversation sent to the API.
const replyViews = new WeakMap();

// Normalize only the fence markers. Leave source indentation and escapes intact.
function fenceLine(line) {
  return line.replace(/[\u200b\ufeff]/g, "").replace(/\\`/g, "`").trim();
}

function bareLanguage(text) {
  if (/^(?:async\s+)?def\s+\w+\s*\(|^from\s+\S+\s+import\s+|^import\s+[\w.]+\s*$/m.test(text.trimStart().split("\n",1)[0])) return "python";
  if (/^\s*(?:select\s+[\s\S]+?\bfrom\s+|insert\s+into\s+|create\s+table\s+|update\s+\S+\s+set\s+|delete\s+from\s+|with\s+\w+\s+as\s*\()/i.test(text)) return "sql";
  if (/^\s*(?:(?:const|let|var)\s+\w+\s*=|(?:async\s+)?function\s+\w+\s*\()/.test(text)) return "javascript";
  return "";
}

function renderReply(message) {
  if (replyViews.has(message)) return replyViews.get(message);
  const view = document.createElement("div");
  view.className = "reply";
  const lines = message.content.replace(/\r\n?/g, "\n").split("\n");
  let start = 0;
  for (let i = 0; i < lines.length; i++) {
    const opening = fenceLine(lines[i]).match(/^(`{3,}|~{3,})\s*([^\s`~]*)/);
    if (!opening) continue;
    appendProse(view, lines.slice(start, i));
    const fence = opening[1];
    const closing = new RegExp("^" + fence[0] + "{" + fence.length + ",}$");
    start = ++i;
    // A token limit can cut off the closing fence.
    while (i < lines.length && !closing.test(fenceLine(lines[i]))) i++;
    view.append(codeBlock(lines.slice(start, i).join("\n"), opening[2]));
    start = i + 1;
  }
  const language = start === 0 && bareLanguage(message.content);
  if (language) view.append(codeBlock(message.content, language));
  else appendProse(view, lines.slice(start));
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

function highlightCode(code, source, info) {
  const tag = info.toLowerCase().replace(/^language-/, "");
  const lang = ({python3:"python", py3:"python", postgres:"postgresql", pgsql:"postgresql",
    mssql:"ms sql", tsql:"ms sql", nodejs:"javascript", zsh:"bash"})[tag] || tag;
  const cm = window.CodeMirror;
  const mode = cm && lang && (cm.findModeByName(lang) || cm.findModeByExtension(lang)
    || cm.findModeByMIME(lang) || cm.findModeByFileName(lang));
  if (mode) {
    const tokens = document.createDocumentFragment();
    cm.runMode(source, mode.mime, (text, style) => {
      if (!style) return tokens.append(text);
      const span = document.createElement("span");
      span.className = "cm-" + style.replace(/ +/g, " cm-");
      span.textContent = text;
      tokens.append(span);
    });
    code.replaceChildren(tokens);
    return mode.name;
  }
  // Use automatic detection for unlabeled snippets and less common fences.
  const hl = window.hljs;
  if (!hl) return info || "Code";
  if (hl.getLanguage(lang)) code.className = "language-" + lang;
  hl.highlightElement(code);
  return info || hl.getLanguage(code.result?.language || "")?.name || "Code";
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
  try {
    label.textContent = highlightCode(code, source, info || bareLanguage(source));
  } catch {
    // A missing or incompatible grammar must never hide the block or copy action.
    code.textContent = source;
    label.textContent = info || "Code";
  }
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
