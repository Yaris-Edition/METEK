// Обычные ссылки и GET-форма остаются рабочими без скрипта.
(() => {
  "use strict";
  const root = document.querySelector("#katalog");
  let results = document.querySelector("#catalogResults");
  if (!root || !results || !window.fetch || !window.AbortController || !history.pushState) return;
  const form = root.querySelector("form[data-search]");
  const input = form.elements.q;
  const suggestions = form.querySelector(".sug");
  const multi = root.querySelector("#catalogMulti");
  const status = root.querySelector("#catalogStatus");
  const tabs = () => results.querySelector("#serverGroupTabs");
  const slug = link => decodeURIComponent(link.pathname.split("/").pop());
  const selected = () => [...tabs().querySelectorAll("a.active")].map(slug);
  let desired = selected();
  let controller, timer, editing = false;

  function revealActive() {
    const row = tabs(), link = row.querySelector("a.active");
    if (!link) return;
    const rect = link.getBoundingClientRect(), box = row.getBoundingClientRect();
    if (rect.left < box.left || rect.right > box.right)
      row.scrollLeft += rect.left - box.left - (box.width - rect.width) / 2;
  }
  multi.checked = results.dataset.multi === "1";
  root.querySelector("#catalogOptions").hidden = false;
  revealActive();

  function cancel() {
    clearTimeout(timer);
    controller?.abort();
    results.removeAttribute("aria-busy");
  }

  async function navigate(url, mode = "push", live = false) {
    cancel();
    if (!live) {
      editing = false;
      suggestions.hidden = true;
      suggestions.replaceChildren();
    }
    const request = controller = new AbortController();
    results.setAttribute("aria-busy", "true");
    try {
      const response = await fetch(url, {
        headers: {"X-Catalog-Fragment": "1"}, signal: request.signal
      });
      if (!response.ok) throw Error("HTTP " + response.status);
      const html = await response.text();
      if (request.signal.aborted) return;
      const template = document.createElement("template");
      template.innerHTML = html;
      const next = template.content.querySelector("#catalogResults");
      if (!next?.querySelector("#serverPriceBody")) throw Error("Missing catalog");
      const data = next.dataset;
      const left = tabs().scrollLeft;
      const focused = tabs().contains(document.activeElement) ? document.activeElement.href : null;
      if (mode === "push" && url.href !== location.href) history.pushState(null, "", url);
      if (mode === "replace") history.replaceState(null, "", url);
      results.replaceWith(next);
      results = next;
      tabs().scrollLeft = left;
      if (focused) [...tabs().querySelectorAll("a")].find(a => a.href === focused)?.focus({preventScroll:true});
      if (mode === "pop" || !data.query && !url.search) revealActive();
      desired = selected();
      multi.checked = data.multi === "1";
      if (!live) input.value = data.query;
      editing = live;
      document.title = data.title;
      const photo = document.querySelector(".photo-head > .photo");
      if (photo && !photo.classList.contains("photo-" + data.cover)) {
        photo.className = "photo photo-" + data.cover;
        photo.querySelector("img").src = "/assets/photos/" + data.cover + ".jpg";
      }
      root.querySelector("#stampText").textContent = data.stamp ? "Прайс от " + data.stamp : "Прайс пока не загружен";
      status.textContent = "Позиций в каталоге: " + data.count;
    } catch (error) {
      if (request.signal.aborted) return;
      results.removeAttribute("aria-busy");
      desired = selected();
      if (mode === "pop") location.reload();
      else if (!live) location.assign(url.href);
      else {
        status.textContent = "Не удалось обновить каталог. Нажмите Найти для повтора.";
        suggestions.hidden = false;
        suggestions.textContent = status.textContent;
      }
    }
  }

  function search(live) {
    const url = new URL(form.action);
    if (input.value.trim()) url.searchParams.set("q", input.value.trim());
    navigate(url, editing ? "replace" : "push", live);
  }
  input.addEventListener("input", event => {
    cancel();
    desired = selected();
    if (!event.isComposing) timer = setTimeout(() => search(true), 300);
  });
  form.addEventListener("submit", event => {
    event.preventDefault();
    search(false);
  });
  // Существующий автокомплит обрабатывает стрелки и Escape.
  form.addEventListener("keydown", event => {
    const link = suggestions.querySelector("a.sel");
    if (event.key === "Enter" && !event.isComposing && link && !suggestions.hidden) {
      event.preventDefault();
      event.stopPropagation();
      link.click();
    }
  }, true);

  function groupsURL() {
    const url = new URL("/katalog", location.origin);
    desired.forEach(value => url.searchParams.append("group", value));
    return url;
  }
  multi.addEventListener("change", () => {
    if (!multi.checked && desired.length)
      navigate(new URL("/katalog/" + encodeURIComponent(desired[0]), location.origin));
  });
  root.addEventListener("click", event => {
    const link = event.target.closest("a[href]");
    if (!link || event.defaultPrevented || event.button !== 0 || event.ctrlKey ||
        event.metaKey || event.shiftKey || event.altKey || link.target ||
        link.origin !== location.origin || !/^\/katalog(\/|$)/.test(link.pathname)) return;
    event.preventDefault();
    if (multi.checked && tabs().contains(link)) {
      const value = slug(link);
      if (!desired.includes(value)) desired.push(value);
      else if (desired.length > 1) desired = desired.filter(item => item !== value);
      navigate(groupsURL());
    } else {
      desired = [];
      navigate(new URL(link.href));
    }
  });
  window.addEventListener("popstate", () => navigate(new URL(location.href), "pop"));
})();
