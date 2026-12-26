// The pages' only script, an enhancement: every page works without it.
// - Progress: a page that shows an operation under way, or a form's answer just after something
//   was asked for (main[data-poll]; the operations' elements [data-op]), asks /progress every few
//   seconds and updates each bar. It reloads itself, so it shows the outcome, when an operation it
//   watches (main[data-watch]: key=state as shown) begins or ends, or its state changes; never
//   while an upload runs. It polls about half an hour while busy (main[data-busy]), else two
//   minutes.
// - Uploads: a form[data-upload] is sent by XMLHttpRequest to show the upload's percent, then
//   the browser goes where the portal's answer led (its 303), as without the script.
"use strict";

(function () {
  const POLL_MS = 4000;
  const ROUNDS_BUSY = 450; // about half an hour; then a reload by hand
  const ROUNDS_ASKED = 30; // two minutes after a form's answer
  let uploading = false;

  function setBar(bar, percent) {
    if (typeof percent === "number") {
      bar.value = percent;
      bar.textContent = percent + " %";
    } else {
      bar.removeAttribute("value");
      bar.textContent = "";
    }
  }

  function setText(element, selector, text) {
    const target = element.querySelector(selector);
    if (target) {
      target.textContent = text || "";
      target.hidden = !text;
    }
  }

  function update(element, op) {
    setText(element, ".op-stage", op.stage);
    setText(element, ".op-percent", typeof op.percent === "number" ? op.percent + " %" : "");
    setText(element, ".op-elapsed", op.elapsed);
    setText(element, ".op-detail", op.detail);
    const bar = element.querySelector("progress");
    if (bar) {
      setBar(bar, op.percent);
    }
  }

  function sameKeys(left, right) {
    return left.size === right.size && [...left].every((key) => right.has(key));
  }

  function watchedStates(main) {
    const states = new Map();
    (main.dataset.watch || "").split(" ").filter(Boolean).forEach(function (pair) {
      const at = pair.indexOf("=");
      states.set(at < 0 ? pair : pair.slice(0, at), at < 0 ? "" : pair.slice(at + 1));
    });
    return states;
  }

  function changed(main, data) {
    const has = (object, key) => Object.prototype.hasOwnProperty.call(object, key);
    const ops = data && typeof data.ops === "object" && data.ops ? data.ops : {};
    const states = data && typeof data.states === "object" && data.states ? data.states : {};
    const watched = watchedStates(main);
    const now = new Set([...watched.keys()].filter((key) => has(ops, key)));
    const shown = new Set([...document.querySelectorAll("[data-op]")].map((element) => element.dataset.op));
    // A state the page showed and /progress reports otherwise (a key it does not report: not known).
    const moved = [...watched].some(([key, state]) => has(states, key) && String(states[key]) !== state);
    return { ops, reload: moved || !sameKeys(now, shown) };
  }

  function poll(main, round) {
    if (round >= (main.hasAttribute("data-busy") ? ROUNDS_BUSY : ROUNDS_ASKED)) {
      return;
    }
    window.setTimeout(function () {
      fetch(main.dataset.poll, { cache: "no-store", credentials: "same-origin", headers: { Accept: "application/json" } })
        .then((answer) => (answer.ok ? answer.json() : Promise.reject(new Error(String(answer.status)))))
        .then(function (data) {
          const found = changed(main, data);
          if (found.reload && !uploading) {
            window.location.reload();
            return;
          }
          document.querySelectorAll("[data-op]").forEach(function (element) {
            if (found.ops[element.dataset.op]) {
              update(element, found.ops[element.dataset.op]);
            }
          });
          poll(main, round + 1);
        })
        .catch(() => poll(main, round + 1));
    }, POLL_MS);
  }

  function upload(event) {
    const form = event.currentTarget;
    const box = form.querySelector(".upload-progress");
    if (!box || !window.FormData || !window.XMLHttpRequest) {
      return;
    }
    event.preventDefault();
    const bar = box.querySelector("progress");
    const text = box.querySelector(".upload-text");
    const target = new URL(form.action, window.location.href).href;
    box.hidden = false;
    uploading = true;
    form.querySelectorAll("button").forEach((button) => (button.disabled = true));
    const request = new XMLHttpRequest();
    request.open("POST", target);
    request.upload.addEventListener("progress", function (progress) {
      if (progress.lengthComputable && progress.total > 0) {
        const percent = Math.floor((progress.loaded * 100) / progress.total);
        setBar(bar, percent);
        text.textContent = box.dataset.uploading.replace("{percent}", String(percent));
      }
    });
    request.addEventListener("load", function () {
      // The portal answers a form with a 303 to its page (followed here): go there. Anything else
      // (too large, refused) is no page: say so and let the person try again.
      if (request.responseURL && request.responseURL !== target) {
        window.location.assign(request.responseURL);
        return;
      }
      failed();
    });
    request.addEventListener("error", failed);
    function failed() {
      uploading = false;
      text.textContent = box.dataset.failed;
      form.querySelectorAll("button").forEach((button) => (button.disabled = false));
    }
    request.send(new FormData(form));
  }

  document.querySelectorAll("form[data-upload]").forEach((form) => form.addEventListener("submit", upload));
  const main = document.getElementById("main");
  if (main && main.dataset.poll) {
    poll(main, 0);
  }
})();
