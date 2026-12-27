// The pages' only script, an enhancement: every page works without it.
// - Progress: a page that shows an operation under way, or a form's answer just after something
//   was asked for (main[data-poll]; the operations' elements [data-op]), asks /progress every few
//   seconds and updates each bar. It reloads itself, so it shows the outcome, when an operation it
//   watches (main[data-watch]: key=state as shown) begins or ends, or its state changes; never
//   while an upload runs. It polls about half an hour while busy (main[data-busy]), else two
//   minutes.
// - Under way: the header's list (details[data-running], on every page of the signed-in) shows
//   what is under way for the person, whatever page they are on; it is kept up to date from the
//   same /progress while it lists something. A hidden tab asks nothing (browsers slow its timers
//   anyway); when it is shown again (visibilitychange, or a page restored from the back-forward
//   cache) it asks at once and starts counting its rounds anew, so a page left for a while shows
//   what happened meanwhile.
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
    element.classList.toggle("stale", Boolean(op.stale));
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

  // What ended badly and was dismissed here (localStorage, per browser; without it, for the page).
  const DISMISSED = "portal-dismissed";
  let dismissedHere = [];

  function dismissed() {
    try {
      const kept = JSON.parse(window.localStorage.getItem(DISMISSED) || "[]");
      return Array.isArray(kept) ? kept.concat(dismissedHere) : dismissedHere;
    } catch (error) {
      return dismissedHere;
    }
  }

  function dismiss(key) {
    dismissedHere = dismissedHere.concat([key]);
    try {
      // The newest hundred: an old failure's key never comes back.
      const kept = dismissed().filter((item, at, all) => all.indexOf(item) === at).slice(-100);
      window.localStorage.setItem(DISMISSED, JSON.stringify(kept));
    } catch (error) {
      // Private mode, storage off: dismissed for this page only.
    }
  }

  function summary(header, active, ended) {
    const text = (count, one, many) => (count === 1 ? one : many.replace("{count}", String(count)));
    const parts = [];
    if (active) {
      parts.push(text(active, header.dataset.one, header.dataset.many));
    }
    if (ended) {
      parts.push(text(ended, header.dataset.failedOne, header.dataset.failedMany));
    }
    header.querySelector(".running-count").textContent = parts.join(", ");
    header.dataset.active = String(active);
    header.classList.toggle("has-failed", ended > 0);
    header.hidden = active + ended === 0;
  }

  function runningList(header, ops) {
    const list = header.querySelector(".running-list");
    const gone = dismissed();
    const keys = Object.keys(ops).filter((key) => !(ops[key].failed && gone.includes(key)));
    list.replaceChildren(
      ...keys.map(function (key) {
        const op = ops[key];
        const item = document.createElement("li");
        const link = document.createElement("a");
        const label = document.createElement("strong");
        const stage = document.createElement("span");
        item.dataset.key = key;
        item.classList.toggle("failed", Boolean(op.failed));
        link.href = typeof op.href === "string" && op.href.startsWith("/") ? op.href : "/servers";
        label.textContent = op.label || "";
        stage.textContent = (op.stage || "") + (typeof op.percent === "number" ? " · " + op.percent + " %" : "");
        link.append(label, " ", stage);
        item.append(link);
        return item;
      })
    );
    const ended = keys.filter((key) => ops[key].failed).length;
    summary(header, keys.length - ended, ended);
  }

  // A failure's card (data-failure) and its line in the header: hidden once dismissed.
  function hideDismissed(header) {
    const gone = dismissed();
    document.querySelectorAll("[data-failure]").forEach(function (card) {
      card.hidden = gone.includes(card.dataset.failure);
    });
    if (header) {
      const items = [...header.querySelectorAll(".running-list li")];
      items.forEach((item) => item.classList.contains("failed") && gone.includes(item.dataset.key) && item.remove());
      const left = [...header.querySelectorAll(".running-list li")];
      const ended = left.filter((item) => item.classList.contains("failed")).length;
      summary(header, left.length - ended, ended);
    }
  }

  const main = document.getElementById("main");
  const header = document.querySelector("[data-running]");
  let round = 0;
  let timer = 0;

  function watching() {
    return Boolean(main && main.dataset.poll) && round < (main.hasAttribute("data-busy") ? ROUNDS_BUSY : ROUNDS_ASKED);
  }

  // The header asks while something is under way (a failure alone changes nothing by waiting).
  function listing() {
    return Boolean(header && Number(header.dataset.active || "0") > 0) && round < ROUNDS_BUSY;
  }

  function schedule(delay) {
    window.clearTimeout(timer);
    if (!document.hidden && (watching() || listing())) {
      timer = window.setTimeout(() => poll(false), delay);
    }
  }

  // One answer counts at a time: a newer poll (a tab shown again) or a hidden tab discards the
  // one still under way (generation), so an older answer never overwrites a newer one.
  let generation = 0;

  function poll(resumed) {
    if (document.hidden) {
      return;
    }
    const mine = ++generation;
    fetch("/progress", { cache: "no-store", credentials: "same-origin", headers: { Accept: "application/json" } })
      .then((answer) => (answer.ok ? answer.json() : Promise.reject(new Error(String(answer.status)))))
      .then(function (data) {
        if (mine !== generation) {
          return;
        }
        const found = changed(main, data);
        // A page that polls compares at every answer; one that does not (nothing under way when it
        // was made) once, when its tab is shown again: something may have begun meanwhile.
        if (main && main.dataset.watch !== undefined && (resumed || (main.dataset.poll && watching()))) {
          if (found.reload && !uploading) {
            window.location.reload();
            return;
          }
          document.querySelectorAll("[data-op]").forEach(function (element) {
            if (found.ops[element.dataset.op]) {
              update(element, found.ops[element.dataset.op]);
            }
          });
        }
        if (header) {
          runningList(header, found.ops);
        }
      })
      .catch(() => undefined)
      .finally(function () {
        if (mine === generation) {
          round += 1;
          schedule(POLL_MS);
        }
      });
  }

  // A tab hidden: nothing asked until it is shown. Shown again, or a page back from the
  // back-forward cache: ask at once, with a fresh count.
  function visibility() {
    window.clearTimeout(timer);
    if (document.hidden) {
      generation += 1;
    } else {
      back();
    }
  }

  function back() {
    if (!document.hidden && (header || (main && (main.dataset.poll || main.dataset.watch !== undefined)))) {
      round = 0;
      window.clearTimeout(timer);
      poll(true);
    }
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
  document.querySelectorAll("[data-failure] [data-dismiss]").forEach(function (button) {
    button.hidden = false;
    button.addEventListener("click", function () {
      dismiss(button.dataset.dismiss);
      hideDismissed(header);
    });
  });
  hideDismissed(header);
  document.addEventListener("visibilitychange", visibility);
  window.addEventListener("pageshow", (event) => event.persisted && back());
  schedule(POLL_MS);
})();
