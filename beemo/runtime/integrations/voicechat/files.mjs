const el = id => document.getElementById(id);
const node = (tag, text) => Object.assign(document.createElement(tag), {textContent:text});
const join = (parent, name) => parent ? parent + "/" + name : name;
let receipt = {state:"idle", packets:[]};
let branchRequest, previewRequest, hover, current = "", initialized = false;
let rootName = "Collection";
let generation;
export function collectionChanged(next) {
  if (generation !== undefined && generation !== next) {
    initialized = false;
    if (!el("file-view").hidden) {initialized = true; browse(current);}
  }
  generation = next;
}

async function json(endpoint, params, signal) {
  const response = await fetch(endpoint + "?" + new URLSearchParams(params), {signal});
  if (!response.ok) throw Error(response.status === 404 ? "No collection attached." : "Index unavailable.");
  return response.json();
}

function breadcrumbs() {
  const nav = el("file-path");
  nav.replaceChildren();
  let path = "";
  for (const name of [rootName, ...(current ? current.split("/") : [])]) {
    const target = path = nav.childElementCount ? join(path, name) : "";
    const crumb = node("button", name);
    crumb.onclick = () => browse(target);
    nav.append(crumb);
  }
}

async function preview(path) {
  previewRequest?.abort();
  const controller = previewRequest = new AbortController();
  try {
    const result = await json("file-preview.json", {path}, controller.signal);
    if (controller !== previewRequest) return;
    el("file-preview").replaceChildren(node("small", "File preview"), node("h3", path.split("/").at(-1)),
      node("p", result.text));
  } catch (error) {
    if (!controller.signal.aborted) el("file-preview").textContent = error.message;
  }
}

async function browse(path, after = "", descend = false) {
  clearTimeout(hover);
  branchRequest?.abort();
  previewRequest?.abort();
  const controller = branchRequest = new AbortController();
  const tree = el("file-tree");
  if (!after) {
    current = path;
    el("file-preview").replaceChildren();
    tree.replaceChildren(node("small","Loading…"));
    breadcrumbs();
  }
  try {
    const result = await json("branch.json", {path,after}, controller.signal);
    if (controller.signal.aborted) return;
    rootName = result.root;
    if (descend && !result.next && result.items.length === 1 && result.items[0].kind === "folder")
      return browse(join(path,result.items[0].name), "", true);
    breadcrumbs();
    if (!after) {
      tree.replaceChildren();
      const parts = path.split("/").filter(Boolean);
      for (let depth = 0; depth < parts.length; depth++) {
        const ancestor = parts.slice(0,depth+1).join("/");
        const row = node("button", "▾  " + parts[depth]);
        row.className = "file-ancestor";
        row.style.setProperty("--depth", Math.min(depth,7));
        row.onclick = () => browse(ancestor);
        tree.append(row);
      }
    }
    tree.querySelector(".file-more")?.remove();
    for (const {name,kind} of result.items) {
      const child = join(path,name);
      const button = node("button", "");
      button.dataset.kind = kind;
      button.dataset.path = child;
      button.style.setProperty("--depth", Math.min(7,path.split("/").filter(Boolean).length));
      const symbol = node("span", kind === "folder" ? "▸" : "▤");
      symbol.setAttribute("aria-hidden","true");
      button.append(symbol,node("span",name));
      const visit = () => kind === "folder" ? browse(child,"",true) : preview(child);
      button.onclick = visit;
      button.onpointerenter = event => {
        clearTimeout(hover);
        if (event.pointerType === "mouse") hover = setTimeout(visit, 400);
      };
      button.onpointerleave = () => clearTimeout(hover);
      button.onfocus = () => { if (kind === "file") preview(child); };
      button.onkeydown = e => {if (e.key === "ArrowRight") {e.preventDefault();visit();}};
      button.onwheel = e => {
        if ((e.ctrlKey || e.metaKey) && e.deltaY < 0 && kind === "folder") {e.preventDefault();visit();}
      };
      tree.append(button);
    }
    if (!tree.childElementCount) tree.append(node("small","No indexed files."));
    if (result.next) {
      const more = node("button","More files");
      more.className = "file-more";
      more.onclick = () => browse(path,result.next);
      tree.append(more);
      const observer = new IntersectionObserver(entries => {
        if (entries.some(e => e.isIntersecting)) {observer.disconnect(); if (!controller.signal.aborted) more.click();}
      });
      observer.observe(more);
      controller.signal.addEventListener("abort", () => observer.disconnect(), {once:true});
    }
    highlight();
  } catch (error) {
    if (!controller.signal.aborted) {
      tree.replaceChildren(node("small", error.message));
      initialized = false;
    }
  }
}

function highlight() {
  const paths = receipt.packets.flatMap(packet => packet.items.map(item => item.file));
  for (const row of el("file-tree").querySelectorAll("[data-path]")) {
    row.classList.toggle("in-context", paths.some(path => path === row.dataset.path || path.startsWith(row.dataset.path + "/")));
  }
}

export function receiveFiles(value) {
  receipt = value;
  if (el("file-view").hidden) return;
  render();
}

function render() {
  el("file-request").textContent = receipt.request || "";
  const inputs = el("file-inputs");
  inputs.replaceChildren();
  el("file-state").textContent = ({idle:"No document input for this turn.",retrieving:"Retrieving relevant passages…",
    supplied:"Document inputs supplied",attached:"Document context attached",error:"Retrieval unavailable"})[receipt.state];
  for (const [index,packet] of receipt.packets.entries()) {
    inputs.append(node("h3", "Lecture reader · request " + (index + 1)));
    for (const item of packet.items) {
      const row = node("section","");
      if (item.image_sha256) {
        const image = document.createElement("img");
        image.loading = "lazy"; image.alt = "Page " + item.page + " supplied to the reader";
        image.src = "context-page.jpg?image=" + encodeURIComponent(item.image_sha256);
        row.append(image);
      }
      const info = node("div","");
      const location = item.page ? "p. " + item.page : item.lines ? "lines " + item.lines.join("–") : "catalogue";
      info.append(node("small",[item.source,location].filter(Boolean).join(" · ")),node("h4",item.file),node("pre",item.text));
      row.append(info); inputs.append(row);
    }
  }
  if (receipt.foreground) inputs.append(node("h3","Voice agent input"),node("pre",receipt.foreground));
  highlight();
}

export function openFiles() {
  if (!initialized) {initialized = true; browse("", "", true);}
  render();
}
