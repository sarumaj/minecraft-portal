// The pages' only script, an enhancement: every page works without it.
// - Progress: a page that shows an operation under way, or a form's answer just after something
//   was asked for (main[data-poll]; the operations' elements [data-op]), asks /progress every few
//   seconds and updates each bar. It reloads itself, so it shows the outcome, when an operation it
//   watches (main[data-watch]: key=state as shown) begins or ends, or its state changes; never
//   while an upload runs. It asks every few seconds for about half an hour while busy
//   (main[data-busy]), else two minutes, then less and less often, once a minute at last: it
//   never stops by itself. A page that watches something but shows nothing under way looks again
//   every minute, so what changed elsewhere (a start by someone else, players joining) shows.
// - No lost work: while the person types in a field, has changed one or has a confirmation open,
//   a change shows the news line (main [data-news]) with a button to show it instead of a reload.
//   An ended sign-in (/progress answers 401 or 403) says so there and stops asking.
// - Sending: a form sent shows "Sending…" on its button and is not sent again (a double click
//   would ask twice) until the page is left, or after a while when nothing happened.
// - Under way: the header's list (details[data-running], on every page of the signed-in) shows
//   what is under way for the person, whatever page they are on; it is kept up to date from the
//   same /progress while it lists something. A hidden tab asks nothing (browsers slow its timers
//   anyway); when it is shown again (visibilitychange, or a page restored from the back-forward
//   cache) it asks at once and starts counting its rounds anew, so a page left for a while shows
//   what happened meanwhile.
// - Uploads: a form[data-upload] is sent in chunks the portal keeps (resumable.py), each with its
//   SHA-256, so a page left, reloaded or discarded loses at most the chunk under way: the upload's
//   ticket is kept in localStorage, the page offers to go on, and the same file chosen again (its
//   name, size, first and last bytes checked) goes on from where it stopped. A lost connection
//   pauses it and it goes on by itself. While it runs, the page's other links and forms open in a
//   new tab, so moving around the panel does not stop it. At the end the browser goes where the
//   portal's answer leads, as without the script. A browser without what this needs (crypto.subtle,
//   fetch) sends the form by XMLHttpRequest with its percent, as before.
// - Live: where the page names the live stream (main[data-stream]), what it shows changes at once
//   (Server-Sent Events from /live: progress, usage, console, the log's new lines); polling stays
//   beside it, slower while the stream is open, and alone without it.
// - Files: the files page's folders (details[data-folder]) stay as the person opened or closed
//   them while the tab lives (sessionStorage, per server), also when the page loads itself again;
//   "Open all folders" and "Close all folders" are shown.
// - Pages: a long list ([data-pages]: its rows per page; data-page: the one the portal showed)
//   turns its pages here (nav[data-pager]) without asking the portal again; the address keeps the
//   page (?<key>-page=N), so a reload or a link shows it. Its filter box ([data-filter], hidden
//   without the script) shows the rows whose text has what was typed, from the first page. The
//   page and the filter are kept for the tab (sessionStorage) and come back after a reload, going
//   back, or a form sent from the list (its answer shows the page the row was on).
// - Times: each time the portal shows (time[data-time], its datetime in UTC) is shown in the
//   browser's own zone, as "2026-12-24 11:05" (data-time "date") or "11:05" ("clock"), the
//   portal's UTC text kept as its title; also in the parts put in place later.
"use strict";

(function () {
  const POLL_MS = 4000;
  const ROUNDS_BUSY = 450; // about half an hour at POLL_MS; then less often
  const ROUNDS_ASKED = 30; // two minutes after a form's answer; then less often
  const SLOWEST_MS = 60000; // the longest wait between two asks, also of a page with nothing under way
  const SLOWER = 1.5;
  const SENDING_MS = 15000; // a form sent and still here after this: it may be sent again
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
    if (typeof op.ends === "number") {
      element.dataset.ends = String(op.ends);
      delete element.dataset.endsAt;
    } else {
      delete element.dataset.ends;
      setText(element, ".op-countdown", "");
    }
  }

  // The times in root shown in the browser's zone (above), each once.
  function localTimes(root) {
    const two = (number) => String(number).padStart(2, "0");
    root.querySelectorAll("time[data-time][datetime]:not([data-local])").forEach(function (element) {
      const moment = new Date(element.getAttribute("datetime"));
      if (Number.isNaN(moment.getTime())) {
        return;
      }
      const clock = two(moment.getHours()) + ":" + two(moment.getMinutes());
      const day = String(moment.getFullYear()).padStart(4, "0") + "-" + two(moment.getMonth() + 1) + "-" + two(moment.getDate());
      element.title = element.textContent;
      element.textContent = element.dataset.time === "clock" ? clock : day + " " + clock;
      element.dataset.local = "";
    });
  }

  // A step that ends by itself (a stop's or restart's countdown for the players): its seconds
  // left, counted down here every second from what the page or /progress last said.
  function countdowns() {
    document.querySelectorAll("[data-ends][data-countdown]").forEach(function (element) {
      if (!element.dataset.endsAt) {
        element.dataset.endsAt = String(Date.now() + Number(element.dataset.ends) * 1000);
      }
      const left = Math.max(0, Math.round((Number(element.dataset.endsAt) - Date.now()) / 1000));
      setText(element, ".op-countdown", element.dataset.countdown.replace("{seconds}", String(left)));
    });
  }
  window.setInterval(countdowns, 1000);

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
    // The bars of watched keys alone: a request just sent (sent-<id>) is none /progress knows.
    const shown = new Set(
      [...document.querySelectorAll("[data-op]")].map((element) => element.dataset.op).filter((key) => watched.has(key))
    );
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

  function summary(header, active, ended, paused) {
    const text = (count, one, many) => (count === 1 ? one : many.replace("{count}", String(count)));
    const parts = [];
    if (active) {
      parts.push(text(active, header.dataset.one, header.dataset.many));
    }
    if (paused) {
      parts.push(text(paused, header.dataset.pausedOne, header.dataset.pausedMany));
    }
    if (ended) {
      parts.push(text(ended, header.dataset.failedOne, header.dataset.failedMany));
    }
    header.querySelector(".running-count").textContent = parts.join(", ");
    header.dataset.active = String(active);
    header.classList.toggle("has-failed", ended > 0);
    header.hidden = active + ended + paused === 0;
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
        item.classList.toggle("paused", Boolean(op.paused));
        link.href = typeof op.href === "string" && op.href.startsWith("/") ? op.href : "/servers";
        label.textContent = op.label || "";
        stage.textContent = (op.stage || "") + (typeof op.percent === "number" ? " · " + op.percent + " %" : "");
        link.append(label, " ", stage);
        if (uploading) {
          // An upload runs on this page: the header's links open in a new tab too (keepPage).
          link.target = "_blank";
          link.rel = "noopener";
        }
        item.append(link);
        return item;
      })
    );
    const ended = keys.filter((key) => ops[key].failed).length;
    const paused = keys.filter((key) => ops[key].paused).length;
    summary(header, keys.length - ended - paused, ended, paused);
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
      const paused = left.filter((item) => item.classList.contains("paused")).length;
      summary(header, left.length - ended - paused, ended, paused);
    }
  }

  const main = document.getElementById("main");
  const header = document.querySelector("[data-running]");
  const news = document.querySelector("[data-news]");
  let round = 0;
  let timer = 0;
  let delay = POLL_MS;
  let failures = 0; // asks in a row without an answer: each waits longer
  let signedOut = false;

  // Whether the page has something to ask about: what it shows under way (data-poll), what it
  // watches (data-watch), or the header's list while it lists something under way.
  function asking() {
    if (signedOut || !main) {
      return false;
    }
    return Boolean(main.dataset.poll) || main.dataset.watch !== undefined || listing();
  }

  function listing() {
    return Boolean(header && Number(header.dataset.active || "0") > 0);
  }

  // The wait before the next ask: POLL_MS within the page's window (busy, just asked, or the
  // header listing something under way), then longer each time up to SLOWEST_MS; a page that
  // only watches asks every SLOWEST_MS.
  function nextDelay() {
    if (failures > 0) {
      return Math.min(POLL_MS * Math.pow(SLOWER, failures), SLOWEST_MS);
    }
    const busy = Boolean(main && main.dataset.poll) || listing();
    const rounds = main && main.hasAttribute("data-busy") ? ROUNDS_BUSY : listing() ? ROUNDS_BUSY : ROUNDS_ASKED;
    if (!busy) {
      return SLOWEST_MS;
    }
    if (round < rounds) {
      return POLL_MS;
    }
    delay = Math.min(Math.max(delay, POLL_MS) * SLOWER, SLOWEST_MS);
    return delay;
  }

  function schedule(wait) {
    window.clearTimeout(timer);
    if (!document.hidden && asking()) {
      timer = window.setTimeout(() => poll(), wait);
    }
  }

  // Whether a reload would lose the person's work: a field they are in or have changed, or a
  // confirmation they opened.
  let edited = false;
  document.addEventListener("input", (event) => event.target.closest && event.target.closest("form") && (edited = true));
  document.addEventListener("change", (event) => event.target.closest && event.target.closest("form") && (edited = true));

  function busyHere() {
    const active = document.activeElement;
    const typing = active && active.closest && active.closest("form") && /^(INPUT|SELECT|TEXTAREA)$/.test(active.tagName);
    return Boolean(edited || typing || document.querySelector("details.confirm[open]"));
  }

  function showNews(text, button) {
    if (!news) {
      return;
    }
    if (text) {
      news.querySelector(".news-text").textContent = text;
    }
    news.querySelector("[data-news-show]").hidden = !button;
    news.hidden = false;
  }

  if (news) {
    news.querySelector("[data-news-show]").addEventListener("click", () => window.location.reload());
  }

  // What the page shows otherwise after a while (data-refresh, seconds: a sent request becoming
  // late, then too old to show) is made again then, as news when the person works.
  function refreshed() {
    if (uploading) {
      return;
    }
    if (busyHere()) {
      showNews("", true);
    } else {
      window.location.reload();
    }
  }
  document.querySelectorAll("[data-refresh]").forEach(function (element) {
    const seconds = Number(element.dataset.refresh);
    if (seconds > 0 && seconds < 86400) {
      window.setTimeout(refreshed, seconds * 1000);
    }
  });

  // One answer counts at a time: a newer poll (a tab shown again) or a hidden tab discards the
  // one still under way (generation), so an older answer never overwrites a newer one.
  let generation = 0;

  function poll() {
    if (document.hidden || signedOut) {
      return;
    }
    const mine = ++generation;
    fetch("/progress", { cache: "no-store", credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (answer) {
        if (mine !== generation) {
          return null;
        }
        if (answer.status === 401 || answer.status === 403) {
          signedOut = true;
          closeStream();
          showNews(news ? news.dataset.signedOut : "", false);
        }
        return answer.ok ? answer.json() : Promise.reject(new Error(String(answer.status)));
      })
      .then(function (data) {
        if (mine !== generation) {
          return;
        }
        failures = 0;
        const found = changed(main, data);
        if (main && main.dataset.watch !== undefined) {
          if (found.reload && !uploading) {
            if (busyHere()) {
              showNews("", true);
            } else {
              window.location.reload();
              return;
            }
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
      .catch(function () {
        // No answer (no connection, the portal restarting): ask less often, never stop.
        if (mine === generation) {
          failures += 1;
        }
      })
      .finally(function () {
        if (mine === generation) {
          round += 1;
          schedule(nextDelay());
        }
      });
  }

  // A tab hidden: nothing asked until it is shown. Shown again, or a page back from the
  // back-forward cache: ask at once, with a fresh count.
  function visibility() {
    window.clearTimeout(timer);
    if (document.hidden) {
      generation += 1;
      closeStream();
    } else {
      back();
      openStream();
    }
  }

  function back() {
    if (!document.hidden && (header || (main && (main.dataset.poll || main.dataset.watch !== undefined)))) {
      round = 0;
      delay = POLL_MS;
      window.clearTimeout(timer);
      poll();
    }
  }

  // A form sent: its button says so, and a second submit (a double click, Enter twice) is
  // dropped until the browser has left the page, or SENDING_MS passed without that.
  const labels = new WeakMap(); // a sending button's own content, back when it may be sent again

  function sending(event) {
    const form = event.target;
    const pending = form instanceof HTMLFormElement ? form.dataset.pending : undefined;
    if (!(form instanceof HTMLFormElement) || form.hasAttribute("data-upload")) {
      return;
    }
    // A GET form says what it waits for (data-pending: a search) or is left alone.
    if (form.method.toLowerCase() !== "post" && !pending) {
      return;
    }
    if (form.dataset.sending) {
      event.preventDefault();
      return;
    }
    if (event.defaultPrevented) {
      return;
    }
    form.dataset.sending = "1";
    const button = event.submitter;
    // The button stays enabled (a disabled one would not send its name and value), only marked.
    const label = pending || (main && main.dataset.sending);
    if (button && label) {
      labels.set(button, [...button.childNodes]);
      button.setAttribute("aria-disabled", "true");
      button.classList.add("sending");
      button.textContent = label;
    }
    window.setTimeout(() => sent(form, button), SENDING_MS);
  }

  function sent(form, button) {
    delete form.dataset.sending;
    if (button && labels.has(button)) {
      button.replaceChildren(...labels.get(button));
      labels.delete(button);
      button.removeAttribute("aria-disabled");
      button.classList.remove("sending");
    }
  }

  document.addEventListener("submit", sending);

  // Results that come after the page (data-results: the mods page's most downloaded, asked of
  // Modrinth only now): the portal's own HTML of them put in place, else its failure's text.
  document.querySelectorAll("[data-results]").forEach(function (box) {
    fetch(box.dataset.results, { credentials: "same-origin", headers: { Accept: "text/html" } })
      .then(function (answer) {
        // The results alone (their header), never a page a redirect led to (a sign-in).
        const fragment = answer.ok && !answer.redirected && answer.headers.get("X-Portal-Fragment") === "mods";
        return fragment ? answer.text() : Promise.reject(new Error(String(answer.status)));
      })
      .then(function (html) {
        const parsed = new DOMParser().parseFromString(html, "text/html");
        box.replaceChildren(...parsed.body.childNodes);
        localTimes(box);
      })
      .catch(function () {
        const note = document.createElement("p");
        note.className = "callout";
        note.textContent = box.dataset.failed || "";
        box.replaceChildren(note);
      });
  });
  document.querySelectorAll("[data-follow]").forEach(function (list) {
    list.scrollTop = list.scrollHeight;
  });
  // Parts that refresh themselves (data-live: the address of their content, data-every: seconds,
  // at least 5, which the answer's X-Portal-Every may change): asked again while the tab is shown,
  // the portal's own HTML put in place; a failed ask keeps what is there and tries again later.
  // While the live stream is open (below) they ask once a minute (the log not at all: the stream
  // brings its lines), and at once when it says their topic (data-topic) changed; one ask at a
  // time, one more after it when asked meanwhile. The stream lost, they ask at their own pace
  // again at once (reschedule). The log the stream asked to begin anew (a reset) that could not
  // be put in place (the reader scrolled up in it, the ask failed) is behind: the stream's lines
  // would leave a gap, so it is asked at its own pace, and at once when the reader is back at its
  // end, until it is in place.
  const loaders = {};
  const reschedulers = [];
  let streaming = false;
  document.querySelectorAll("[data-live]").forEach(function (box) {
    let pending = 0;
    let asking = false;
    let again = false;
    function every() {
      return streaming && !box.dataset.behind ? SLOWEST_MS : Math.max(5, Number(box.dataset.every) || 30) * 1000;
    }
    function later() {
      window.clearTimeout(pending);
      pending = window.setTimeout(() => load(false), every());
    }
    function load(now) {
      window.clearTimeout(pending);
      if (asking) {
        again = true;
        return;
      }
      if (document.hidden || (!now && streaming && box.dataset.topic === "log" && !box.dataset.behind)) {
        later();
        return;
      }
      asking = true;
      // An answer that never comes is given up after 15 s, so the next ask still happens.
      const signal = AbortSignal.timeout(15000);
      fetch(box.dataset.live, { cache: "no-store", credentials: "same-origin", headers: { Accept: "text/html" }, signal })
        .then(function (answer) {
          const fragment = answer.ok && !answer.redirected && answer.headers.get("X-Portal-Fragment") === "live";
          if (fragment && answer.headers.get("X-Portal-Every")) {
            box.dataset.every = answer.headers.get("X-Portal-Every");
          }
          const from = fragment ? answer.headers.get("X-Portal-Log-From") : null;
          return fragment ? answer.text().then((html) => [html, from]) : Promise.reject(new Error(String(answer.status)));
        })
        .then(function ([html, from]) {
          const parsed = new DOMParser().parseFromString(html, "text/html");
          // A list that follows its end (data-follow, the log) stays at its end; while the
          // reader has scrolled up in it, it is not replaced (the lines would move under them).
          const before = box.querySelector("[data-follow]");
          if (before && before.scrollHeight - before.scrollTop - before.clientHeight >= 40) {
            return;
          }
          const focused = before !== null && before.contains(document.activeElement);
          // A part that scrolls itself (the console's answers) stays where its reader left it.
          const scrolled = box.scrollTop;
          box.replaceChildren(...parsed.body.childNodes);
          localTimes(box);
          box.scrollTop = scrolled;
          delete box.dataset.behind;
          if (from) {
            // The log as the portal has it now: the stream goes on from where it ends.
            box.dataset.logFrom = from;
            resync(from);
          }
          const after = box.querySelector("[data-follow]");
          if (after) {
            after.scrollTop = after.scrollHeight;
            if (focused) {
              after.focus({ preventScroll: true });
            }
          }
          box.dispatchEvent(new CustomEvent("live-updated", { bubbles: true }));
        })
        .catch(function () {})
        .finally(function () {
          asking = false;
          if (again) {
            again = false;
            load(true);
          } else {
            later();
          }
        });
    }
    if (box.dataset.topic) {
      loaders[box.dataset.topic] = () => load(true);
    }
    reschedulers.push(() => asking || later());
    // Back at the end of a log that is behind: asked at once (scroll does not bubble: captured).
    box.addEventListener(
      "scroll",
      function (event) {
        const list = event.target;
        if (box.dataset.behind && list.matches && list.matches("[data-follow]")) {
          if (list.scrollHeight - list.scrollTop - list.clientHeight < 40) {
            load(true);
          }
        }
      },
      true
    );
    later();
  });

  // The live stream (main[data-stream], the live mode's /live): one EventSource for what the page
  // shows. "progress" asks /progress at once; "usage" and "console" ask their part again; "log"
  // brings the log's new lines, appended here as the portal shows them (a reset: the part asked
  // again). A stream refused or ended for good leaves the polling as it is and is tried again
  // after a minute (a connection lost: the browser's own retry after 3 s); a hidden tab closes it,
  // shown again it opens from where the log was (its last event's id: the browser's Last-Event-ID
  // on its own reconnects, ?last= on these). "progress" asks at most every PUSHED_MS.
  const LOG_MOST = 500;
  const PUSHED_MS = 2000;
  let source = null;
  let reopen = 0;
  let lastLog = "";
  let pushedAt = 0;
  let pushedTimer = 0;

  // A change pushed: /progress asked at once, or when PUSHED_MS have passed since the last ask.
  function pushed() {
    window.clearTimeout(pushedTimer);
    pushedTimer = window.setTimeout(function () {
      pushedAt = Date.now();
      back();
    }, Math.max(0, pushedAt + PUSHED_MS - Date.now()));
  }

  // The log put anew by its part (a reset, the stream off): the stream reopened from its end.
  function resync(from) {
    lastLog = from;
    if (source) {
      closeStream();
      openStream();
    }
  }

  function appendLog(data) {
    const box = document.querySelector('[data-topic="log"]');
    const list = box ? box.querySelector("[data-follow]") : null;
    if (!box || data.reset || !list || box.dataset.behind) {
      if (box) {
        box.dataset.behind = "1";
      }
      if (loaders.log) {
        loaders.log();
      }
      return;
    }
    const atEnd = list.scrollHeight - list.scrollTop - list.clientHeight < 40;
    const last = list.lastElementChild;
    // The lines' count (the errors-and-warnings view shows some of them: their numbers go on).
    let number = Number(list.dataset.count || (last && last.dataset.n) || "0");
    (Array.isArray(data.lines) ? data.lines : []).forEach(function (line) {
      number += 1;
      const level = line && (line.l === "error" || line.l === "warn") ? line.l : "";
      if (box.dataset.only && !level) {
        return;
      }
      const item = document.createElement("li");
      const code = document.createElement("code");
      item.dataset.n = String(number);
      if (level) {
        item.className = level;
      }
      code.textContent = line && typeof line.t === "string" ? line.t : "";
      item.append(code);
      list.append(item);
    });
    list.dataset.count = String(number);
    while (list.children.length > LOG_MOST) {
      list.firstElementChild.remove();
    }
    if (atEnd) {
      list.scrollTop = list.scrollHeight;
    }
  }

  function closeStream() {
    window.clearTimeout(reopen);
    if (source) {
      source.close();
      source = null;
    }
    streaming = false;
  }

  function openStream() {
    const address = main ? main.dataset.stream : "";
    if (!address || source || document.hidden || signedOut || !window.EventSource) {
      return;
    }
    const url = new URL(address, window.location.href);
    const box = document.querySelector('[data-topic="log"]');
    const from = lastLog || (box && box.dataset.logFrom) || "";
    if (from) {
      url.searchParams.set("last", from);
    }
    const opened = new EventSource(url.href);
    source = opened;
    opened.addEventListener("open", () => (streaming = true));
    opened.addEventListener("error", function () {
      if (streaming) {
        streaming = false;
        reschedulers.forEach((reschedule) => reschedule());
      }
      if (opened.readyState === EventSource.CLOSED && source === opened) {
        closeStream();
        reopen = window.setTimeout(openStream, SLOWEST_MS);
      }
    });
    opened.addEventListener("progress", pushed);
    ["usage", "console"].forEach((topic) => opened.addEventListener(topic, () => loaders[topic] && loaders[topic]()));
    opened.addEventListener("log", function (message) {
      if (message.lastEventId) {
        lastLog = message.lastEventId;
      }
      try {
        appendLog(JSON.parse(message.data));
      } catch (error) {
        appendLog({ reset: true });
      }
    });
  }

  // Back from the back-forward cache: every form may be sent again.
  window.addEventListener("pageshow", function (event) {
    if (event.persisted) {
      document.querySelectorAll("form[data-sending]").forEach((form) => sent(form, form.querySelector(".sending")));
    }
  });

  // Resumable uploads (resumable.py on the portal).
  const HEAD_BYTES = 1 << 20;
  const TAIL_BYTES = 1 << 20;
  const RETRY_MS = 1000;
  const RETRY_MAX_MS = 30000;
  const TRIES_MAX = 8;
  // Refusals that leave the unfinished upload (as RESUME_KEEP on the portal): it may go on later.
  const KEEP = ["resume_busy", "resume_chunk", "read_only", "space", "import_waiting", "server_unavailable"];

  function resumableSupported() {
    return Boolean(window.fetch && window.crypto && window.crypto.subtle && window.File && Blob.prototype.slice);
  }

  function storeKey(form) {
    const address = new URL(form.action, window.location.href);
    return "portal-upload:" + address.pathname + address.search;
  }

  function stored(form) {
    try {
      const value = JSON.parse(window.localStorage.getItem(storeKey(form)) || "null");
      return value && typeof value.ticket === "string" ? value : null;
    } catch (error) {
      return null;
    }
  }

  // Forgets the kept upload only when it is still this one (another tab may have begun another).
  function forget(form, ticket) {
    const saved = stored(form);
    if (saved && saved.ticket === ticket) {
      store(form, null);
    }
  }

  // A refusal after which the kept upload cannot go on (gone, too old, not this person's).
  const FINAL = ["resume_gone", "resume_expired", "resume_ticket"];

  function store(form, value) {
    try {
      if (value) {
        window.localStorage.setItem(storeKey(form), JSON.stringify(value));
      } else {
        window.localStorage.removeItem(storeKey(form));
      }
    } catch (error) {
      // No storage: the upload still goes on while the page is open.
    }
  }

  // The ticket's fields (the part before its signature): its name, size and first bytes' digest.
  function ticketFields(ticket) {
    try {
      const part = ticket.split(".")[0].replace(/-/g, "+").replace(/_/g, "/");
      return JSON.parse(window.atob(part + "===".slice((part.length + 3) % 4)));
    } catch (error) {
      return null;
    }
  }

  async function sha256(blob) {
    const digest = await window.crypto.subtle.digest("SHA-256", await blob.arrayBuffer());
    return [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
  }

  async function step(form, name, headers, body) {
    const address = new URL(form.action, window.location.href);
    address.searchParams.set("step", name);
    const answer = await fetch(address.href, {
      method: "POST",
      credentials: "same-origin",
      cache: "no-store",
      headers: headers,
      body: body,
    });
    let data = {};
    try {
      data = await answer.json();
    } catch (error) {
      data = {};
    }
    return { status: answer.status, body: data && typeof data === "object" ? data : {} };
  }

  function wait(ms) {
    return new Promise((done) => window.setTimeout(done, ms));
  }

  function online() {
    return navigator.onLine === false
      ? new Promise((done) => window.addEventListener("online", () => done(), { once: true }))
      : Promise.resolve();
  }

  // While an upload runs, every other link and form of the page opens in a new tab.
  function keepPage(form, on) {
    const note = form.querySelector(".upload-tabs");
    if (note) {
      note.hidden = !on;
    }
    document.querySelectorAll("a[href], form").forEach(function (element) {
      if (element === form || form.contains(element)) {
        return;
      }
      if (on && !element.hasAttribute("target")) {
        element.setAttribute("target", "_blank");
        element.dataset.uploadTarget = element.getAttribute("rel") || "";
        if (element.tagName === "A") {
          element.setAttribute("rel", ((element.getAttribute("rel") || "") + " noopener").trim());
        }
      } else if (!on && element.dataset.uploadTarget !== undefined) {
        element.removeAttribute("target");
        if (element.tagName === "A") {
          if (element.dataset.uploadTarget) {
            element.setAttribute("rel", element.dataset.uploadTarget);
          } else {
            element.removeAttribute("rel");
          }
        }
        delete element.dataset.uploadTarget;
      }
    });
  }

  function showUpload(box, text) {
    box.hidden = false;
    box.querySelector(".upload-text").textContent = text;
  }

  function uploadFailed(form, box) {
    uploading = false;
    keepPage(form, false);
    showUpload(box, box.dataset.failed);
    form.querySelectorAll("button").forEach((button) => (button.disabled = false));
  }

  // The portal's answer that ends an upload (done, or refused): go to the page it names.
  function follow(form, data, ticket) {
    if (typeof data.next === "string" && data.next.startsWith("/")) {
      if (!KEEP.includes(data.error)) {
        forget(form, ticket);
      }
      uploading = false;
      keepPage(form, false);
      window.location.assign(data.next);
      return true;
    }
    return false;
  }

  // The unfinished upload kept for this form, when the portal still has it and the file is the
  // same: its ticket and offset; else null (an unfinished one of another file is discarded).
  // The unfinished upload kept for this form, when the portal still has it and the file and the
  // choices are the same: its ticket and offset; null to start anew (one of another file, or with
  // other choices, discarded; one the portal no longer has forgotten). A step that could not tell
  // (busy elsewhere, no connection, a server error) throws: the kept upload stays.
  async function resumeFrom(form, box, file, head) {
    const saved = stored(form);
    if (!saved) {
      return null;
    }
    const fields = ticketFields(saved.ticket);
    const ticket = { "X-Upload-Ticket": saved.ticket };
    const chosen = new FormData(form);
    const same =
      fields &&
      fields.name === file.name &&
      fields.size === file.size &&
      fields.head === head &&
      JSON.stringify([...(fields.parts || [])].sort()) === JSON.stringify(chosen.getAll("part").map(String).sort()) &&
      String(fields.player || "") === String(chosen.get("player") || "").trim();
    if (same) {
      const status = await step(form, "status", ticket);
      if (status.status === 200 && typeof status.body.offset === "number") {
        const end = status.body.offset;
        if ((await sha256(file.slice(Math.max(0, end - TAIL_BYTES), end))) === status.body.tail) {
          return { ticket: saved.ticket, offset: end };
        }
      } else if (FINAL.includes(status.body.error)) {
        forget(form, saved.ticket);
        return null;
      } else {
        throw new Error("status " + status.status);
      }
    }
    showUpload(box, box.dataset.other);
    // Forgotten only once discarded (or already gone): else it stays, and this upload stops.
    const discarded = await step(form, "abort", ticket);
    if (discarded.status !== 200 && !FINAL.includes(discarded.body.error)) {
      throw new Error("abort " + discarded.status);
    }
    forget(form, saved.ticket);
    return null;
  }

  async function resumableUpload(form, box) {
    const input = form.querySelector('input[type="file"]');
    const file = input && input.files ? input.files[0] : null;
    if (!file) {
      return;
    }
    const bar = box.querySelector("progress");
    const resume = form.querySelector(".upload-resume");
    if (resume) {
      resume.hidden = true;
    }
    uploading = true;
    form.querySelectorAll("button").forEach((button) => (button.disabled = true));
    showUpload(box, box.dataset.hashing);
    const head = await sha256(file.slice(0, HEAD_BYTES));
    let going = await resumeFrom(form, box, file, head);
    let chunk = 8 << 20;
    if (!going) {
      const fields = new FormData(form);
      const body = {
        token: fields.get("token"),
        name: file.name,
        size: file.size,
        head: head,
        parts: fields.getAll("part"),
        player: fields.get("player") || "",
      };
      const started = await step(form, "start", { "Content-Type": "application/json" }, JSON.stringify(body));
      if (started.status !== 200 || typeof started.body.ticket !== "string") {
        if (!follow(form, started.body, "")) {
          uploadFailed(form, box);
        }
        return;
      }
      going = { ticket: started.body.ticket, offset: 0 };
      chunk = Number(started.body.chunk) || chunk;
      store(form, { ticket: going.ticket, name: file.name, size: file.size });
    }
    keepPage(form, true);
    const ticket = going.ticket;
    let offset = going.offset;
    let delay = RETRY_MS;
    let tries = 0;
    for (;;) {
      const percent = Math.floor((offset * 100) / file.size);
      setBar(bar, percent);
      showUpload(box, box.dataset.uploading.replace("{percent}", String(percent)));
      await online();
      // The file's own bytes first: a file that cannot be read is no reason to wait (it throws).
      const blob = offset < file.size ? file.slice(offset, Math.min(offset + chunk, file.size)) : null;
      const headers = blob
        ? {
            "X-Upload-Ticket": ticket,
            "X-Upload-Offset": String(offset),
            "X-Chunk-Sha256": await sha256(blob),
            "Content-Type": "application/octet-stream",
          }
        : { "X-Upload-Ticket": ticket };
      let answer;
      try {
        answer = await step(form, blob ? "chunk" : "finish", headers, blob || undefined);
      } catch (error) {
        // No connection (or the page frozen and woken): paused, then on again, a while at most.
        answer = null;
      }
      if (answer && answer.status === 200 && typeof answer.body.offset === "number") {
        offset = answer.body.offset;
        tries = 0;
        delay = RETRY_MS;
      } else if (answer && follow(form, answer.body, ticket)) {
        return;
      } else if (answer && answer.status === 409 && typeof answer.body.offset === "number" && tries < TRIES_MAX) {
        // Not where the portal is (a chunk cut short, sent twice, or not right): from its offset.
        offset = answer.body.offset;
        tries += 1;
      } else if ((!answer || answer.status >= 500) && tries < TRIES_MAX * 4) {
        tries += 1;
        showUpload(box, box.dataset.paused.replace("{percent}", String(percent)));
        await wait(delay);
        delay = Math.min(delay * 2, RETRY_MAX_MS);
      } else {
        // Stopped: the upload stays kept, to go on with later from this page.
        uploadFailed(form, box);
        return;
      }
    }
  }

  // An unfinished upload kept for this form: say how far it is and offer to discard it.
  function offerResume(form) {
    const saved = stored(form);
    const resume = form.querySelector(".upload-resume");
    const box = form.querySelector(".upload-progress");
    if (!saved || !resume || !box) {
      return;
    }
    step(form, "status", { "X-Upload-Ticket": saved.ticket })
      .then(function (status) {
        if (status.status !== 200 || typeof status.body.offset !== "number") {
          if (FINAL.includes(status.body.error)) {
            forget(form, saved.ticket);
          }
          return;
        }
        const percent = Math.floor((status.body.offset * 100) / Math.max(1, Number(saved.size) || 1));
        resume.querySelector(".upload-resume-text").textContent = box.dataset.resume
          .replace("{name}", String(saved.name || ""))
          .replace("{percent}", String(percent));
        resume.hidden = false;
        resume.querySelector(".upload-discard").addEventListener("click", function () {
          step(form, "abort", { "X-Upload-Ticket": saved.ticket })
            .then(function (answer) {
              if (answer.status === 200 || FINAL.includes(answer.body.error)) {
                forget(form, saved.ticket);
                resume.hidden = true;
              }
            })
            .catch(() => undefined);
        });
      })
      .catch(() => undefined);
  }

  function upload(event) {
    const form = event.currentTarget;
    const box = form.querySelector(".upload-progress");
    if (box && resumableSupported()) {
      event.preventDefault();
      resumableUpload(form, box).catch(() => uploadFailed(form, box));
      return;
    }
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

  // The files page's tree: the folders open as this tab left them (else as the page says: the
  // top ones), kept on every toggle; the buttons open or close them all.
  function filesTree() {
    const tree = document.querySelector("[data-tree-of]");
    if (!tree) {
      return;
    }
    const key = "files-open:" + tree.dataset.treeOf;
    const folders = Array.from(tree.querySelectorAll("details[data-folder]"));
    let kept = null;
    try {
      kept = JSON.parse(window.sessionStorage.getItem(key) || "null");
    } catch (error) {
      kept = null;
    }
    if (Array.isArray(kept)) {
      folders.forEach((folder) => (folder.open = kept.includes(folder.dataset.folder)));
    }
    function keep() {
      const open = folders.filter((folder) => folder.open).map((folder) => folder.dataset.folder);
      try {
        window.sessionStorage.setItem(key, JSON.stringify(open));
      } catch (error) {
        // Storage refused (a private window's quota): the folders stay as they are for this page.
      }
    }
    folders.forEach((folder) => folder.addEventListener("toggle", keep));
    const tools = document.querySelector("[data-tree-tools]");
    if (tools) {
      tools.hidden = false;
      tools.querySelectorAll("button[data-tree]").forEach(function (button) {
        button.addEventListener("click", function () {
          folders.forEach((folder) => (folder.open = button.dataset.tree === "open"));
          keep();
        });
      });
    }
  }

  // The pager's numbers, as pages.Pages.numbers: the first, the last and those around the
  // current page; 0 for a gap.
  function pageNumbers(page, count) {
    const out = [];
    for (let number = 1; number <= count; number += 1) {
      if (number === 1 || number === count || Math.abs(number - page) <= 1) {
        if (out.length && number - out[out.length - 1] > 1) {
          out.push(0);
        }
        out.push(number);
      }
    }
    return out;
  }

  function pageHref(param, number, id) {
    const url = new URL(window.location.href);
    url.searchParams.set(param, String(number));
    url.hash = id;
    return url.href;
  }

  // The pager as templates/pager.html writes it: Previous, the numbers, Next (disabled at the ends).
  function buildPager(pager, list, param, page, count) {
    const prev = pager.querySelector(".pager-prev");
    const next = pager.querySelector(".pager-next");
    function end(old, number, rel) {
      const made = document.createElement(number ? "a" : "span");
      made.className = old.className;
      made.textContent = old.textContent;
      if (number) {
        made.href = pageHref(param, number, list.id);
        made.rel = rel;
        made.dataset.to = String(number);
      } else {
        made.setAttribute("aria-disabled", "true");
      }
      old.replaceWith(made);
    }
    end(prev, page > 1 ? page - 1 : 0, "prev");
    end(next, page < count ? page + 1 : 0, "next");
    const numbers = pager.querySelector(".pager-pages");
    numbers.textContent = "";
    pageNumbers(page, count).forEach(function (number) {
      const item = document.createElement("li");
      if (number === 0) {
        item.className = "gap";
        item.setAttribute("aria-hidden", "true");
        item.textContent = "…";
      } else {
        const link = document.createElement("a");
        link.className = "button small " + (number === page ? "go" : "quiet");
        link.href = pageHref(param, number, list.id);
        link.dataset.to = String(number);
        link.textContent = String(number);
        link.setAttribute("aria-label", (pager.dataset.pageLabel || "{n}").replace("{n}", String(number)));
        if (number === page) {
          link.setAttribute("aria-current", "page");
        }
        item.append(link);
      }
      numbers.append(item);
    });
    pager.hidden = count < 2;
  }

  function pagedLists() {
    let store = null;
    try {
      store = window.sessionStorage;
    } catch (error) {
      // Storage blocked: nothing is kept, the lists still turn and filter.
    }
    function read(key) {
      try {
        return JSON.parse((store && store.getItem(key)) || "null");
      } catch (error) {
        return null;
      }
    }
    function write(key, value) {
      try {
        if (store) {
          store.setItem(key, JSON.stringify(value));
        }
      } catch (error) {
        // Storage refused (a private window's quota): the page is not kept, the list still turns.
      }
    }
    const back = read("pages-return");
    try {
      if (store) {
        store.removeItem("pages-return");
      }
    } catch (error) {
      // As above.
    }
    const entry = performance.getEntriesByType ? performance.getEntriesByType("navigation")[0] : null;
    const again =
      (back && back.path === window.location.pathname && Date.now() - back.at < 120000) ||
      (entry && (entry.type === "reload" || entry.type === "back_forward"));
    document.querySelectorAll("[data-pages]").forEach(function (list) {
      const size = Number(list.dataset.pages) || 25;
      const param = list.id.slice("list-".length) + "-page";
      const keptAs = "pages:" + window.location.pathname + ":" + list.id;
      const items = Array.from(list.children);
      const rows = items.filter((item) => !item.classList.contains("group-head"));
      const heads = items.filter((item) => item.classList.contains("group-head"));
      const pager = document.querySelector('nav[data-pager="' + list.id + '"]');
      const box = document.querySelector('[data-filter="' + list.id + '"]');
      const input = box ? box.querySelector("input") : null;
      let page = Number(list.dataset.page) || 1;
      let matching = rows;
      function show(turned) {
        const count = Math.max(1, Math.ceil(matching.length / size));
        page = Math.min(Math.max(1, page), count);
        const shown = new Set(matching.slice((page - 1) * size, page * size));
        rows.forEach((row) => (row.hidden = !shown.has(row)));
        rows.forEach((row) => row.removeAttribute("data-first"));
        if (matching.length && (page > 1 || matching[0] !== rows[0])) {
          matching[(page - 1) * size].setAttribute("data-first", "");
        }
        heads.forEach(function (head) {
          let next = head.nextElementSibling;
          let any = false;
          while (next && !next.classList.contains("group-head") && !any) {
            any = !next.hidden;
            next = next.nextElementSibling;
          }
          head.hidden = !any;
        });
        if (pager) {
          buildPager(pager, list, param, page, count);
        }
        const query = input ? input.value.trim() : "";
        if (box) {
          const counted = box.querySelector(".filter-count");
          counted.textContent = query
            ? box.dataset.count.replace("{shown}", String(matching.length)).replace("{total}", String(rows.length))
            : "";
          box.querySelector(".filter-none").hidden = !query || matching.length > 0;
        }
        // A filtered page's number is no address of its own (the filter is not in it).
        const url = new URL(window.location.href);
        if (page > 1 && !query) {
          url.searchParams.set(param, String(page));
        } else {
          url.searchParams.delete(param);
        }
        window.history.replaceState(window.history.state, "", url);
        write(keptAs, { page: page, filter: query });
        if (turned) {
          list.tabIndex = -1;
          list.focus();
        }
      }
      function filter() {
        const query = input.value.trim().toLowerCase();
        matching = query ? rows.filter((row) => row.textContent.toLowerCase().includes(query)) : rows;
      }
      if (pager) {
        pager.addEventListener("click", function (event) {
          const link = event.target.closest("a[data-to]");
          if (link) {
            event.preventDefault();
            page = Number(link.dataset.to);
            show(true);
          }
        });
      }
      if (input) {
        box.hidden = false;
        input.addEventListener("input", function () {
          filter();
          page = 1;
          show(false);
        });
      }
      const kept = again ? read(keptAs) : null;
      if (kept) {
        if (input && kept.filter) {
          input.value = kept.filter;
          filter();
        }
        if (!new URL(window.location.href).searchParams.has(param)) {
          page = Number(kept.page) || 1;
        }
      }
      show(false);
    });
    document.addEventListener(
      "submit",
      function (event) {
        if (event.target.closest && event.target.closest("[data-pages]")) {
          write("pages-return", { path: window.location.pathname, at: Date.now() });
        }
      },
      true,
    );
  }

  document.querySelectorAll("form[data-upload]").forEach(function (form) {
    form.addEventListener("submit", upload);
    if (resumableSupported()) {
      offerResume(form);
    }
  });
  document.querySelectorAll("[data-failure] [data-dismiss]").forEach(function (button) {
    button.hidden = false;
    button.addEventListener("click", function () {
      dismiss(button.dataset.dismiss);
      hideDismissed(header);
    });
  });
  hideDismissed(header);
  localTimes(document);
  filesTree();
  pagedLists();
  document.addEventListener("visibilitychange", visibility);
  window.addEventListener("pageshow", (event) => event.persisted && (back(), openStream()));
  schedule(nextDelay());
  openStream();
})();
