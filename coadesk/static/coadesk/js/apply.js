/* The application form: pick a building, describe the work, see guidance live. */
(function () {
  "use strict";

  var form = document.querySelector("[data-apply-form]");
  if (!form) { return; }

  var prefix = "items";
  var totalInput = form.querySelector("#id_" + prefix + "-TOTAL_FORMS");
  var maxInput = form.querySelector("#id_" + prefix + "-MAX_NUM_FORMS");
  var list = form.querySelector("[data-items]");
  var template = document.getElementById("item-template");
  var addButton = form.querySelector("[data-add-item]");
  var guidance = document.querySelector("[data-guidance]");
  var previewUrl = form.getAttribute("data-preview-url");
  var propertySelect = form.querySelector("[data-property-select]");
  var selectedBox = document.querySelector("[data-selected-property]");

  /* ---------- Work items (Django formset) ---------- */
  function renumber() {
    var items = list.querySelectorAll("[data-item]");
    items.forEach(function (item, index) {
      item.querySelectorAll("input, select, textarea, label").forEach(function (node) {
        ["name", "id", "for"].forEach(function (attr) {
          var value = node.getAttribute(attr);
          if (value) { node.setAttribute(attr, value.replace(new RegExp(prefix + "-(\\d+|__prefix__)-"), prefix + "-" + index + "-")); }
        });
      });
      var title = item.querySelector("[data-item-title]");
      if (title) { title.textContent = "Part " + (index + 1) + " of the work"; }
      var remove = item.querySelector("[data-remove-item]");
      if (remove) { remove.hidden = items.length < 2; }
    });
    totalInput.value = items.length;
    if (addButton && maxInput) { addButton.disabled = items.length >= parseInt(maxInput.value, 10); }
  }

  if (addButton && template) {
    addButton.addEventListener("click", function () {
      var index = parseInt(totalInput.value, 10);
      var html = template.innerHTML.replace(/__prefix__/g, String(index));
      list.insertAdjacentHTML("beforeend", html);
      renumber();
      var added = list.lastElementChild;
      var first = added && added.querySelector("select");
      if (first) { first.focus(); }
    });
  }

  list.addEventListener("click", function (event) {
    var remove = event.target.closest("[data-remove-item]");
    if (!remove) { return; }
    remove.closest("[data-item]").remove();
    renumber();
    schedulePreview();
  });

  /* ---------- Building selection ---------- */
  function showSelected(address, status) {
    if (!selectedBox) { return; }
    if (!address) { selectedBox.hidden = true; return; }
    selectedBox.hidden = false;
    selectedBox.querySelector("[data-address]").textContent = address;
    selectedBox.querySelector("[data-status]").textContent = status || "";
  }

  document.addEventListener("coadesk:property-selected", function (event) {
    var p = event.detail;
    if (!propertySelect) { return; }
    propertySelect.value = String(p.id);
    showSelected(p.address, p.status_label);
    schedulePreview();
  });

  if (propertySelect) {
    propertySelect.addEventListener("change", function () {
      var option = propertySelect.options[propertySelect.selectedIndex];
      showSelected(propertySelect.value ? option.text : "", "");
      document.dispatchEvent(new CustomEvent("coadesk:select-property", { detail: { id: propertySelect.value } }));
    });
  }

  /* ---------- Live guidance ---------- */
  var timer = null;
  var inflight = null;

  function schedulePreview() {
    if (!guidance || !previewUrl) { return; }
    window.clearTimeout(timer);
    timer = window.setTimeout(runPreview, 450);
  }

  function runPreview() {
    var data = new FormData(form);
    data.delete("photos");
    if (inflight) { inflight.abort(); }
    inflight = window.AbortController ? new AbortController() : null;
    guidance.classList.add("loading");
    fetch(previewUrl, {
      method: "POST",
      body: data,
      headers: { "X-Requested-With": "fetch" },
      credentials: "same-origin",
      signal: inflight ? inflight.signal : undefined
    })
      .then(function (response) { return response.ok ? response.text() : Promise.reject(response.status); })
      .then(function (html) {
        guidance.innerHTML = html;
        guidance.classList.remove("loading");
      })
      .catch(function (error) {
        if (error && error.name === "AbortError") { return; }
        guidance.classList.remove("loading");
      });
  }

  form.addEventListener("change", function (event) {
    if (event.target.type === "file") { return; }
    schedulePreview();
  });
  form.addEventListener("input", function (event) {
    if (event.target.tagName === "TEXTAREA" || event.target.type === "text") { schedulePreview(); }
  });

  /* ---------- Photos ---------- */
  var dropzone = form.querySelector("[data-dropzone]");
  var fileInput = dropzone && dropzone.querySelector("input[type=file]");
  var thumbs = form.querySelector("[data-thumbs]");

  function renderThumbs() {
    if (!thumbs || !fileInput) { return; }
    thumbs.innerHTML = "";
    Array.prototype.forEach.call(fileInput.files, function (file) {
      if (!/^image\//.test(file.type)) { return; }
      var img = document.createElement("img");
      img.alt = file.name;
      img.src = URL.createObjectURL(file);
      thumbs.appendChild(img);
    });
  }

  if (dropzone && fileInput) {
    fileInput.addEventListener("change", renderThumbs);
    ["dragenter", "dragover"].forEach(function (name) {
      dropzone.addEventListener(name, function (event) { event.preventDefault(); dropzone.classList.add("drag"); });
    });
    ["dragleave", "drop"].forEach(function (name) {
      dropzone.addEventListener(name, function () { dropzone.classList.remove("drag"); });
    });
    dropzone.addEventListener("drop", function (event) {
      event.preventDefault();
      if (!event.dataTransfer || !event.dataTransfer.files.length || !window.DataTransfer) { return; }
      var transfer = new DataTransfer();
      Array.prototype.forEach.call(fileInput.files, function (f) { transfer.items.add(f); });
      Array.prototype.forEach.call(event.dataTransfer.files, function (f) { transfer.items.add(f); });
      fileInput.files = transfer.files;
      renderThumbs();
    });
  }

  renumber();
  if (propertySelect && propertySelect.value) {
    var opt = propertySelect.options[propertySelect.selectedIndex];
    showSelected(opt.text, "");
  }
  schedulePreview();
})();
