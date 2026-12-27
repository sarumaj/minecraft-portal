// The passkey pages' script (LOCAL_ACCOUNTS=1): WebAuthn has no HTML form of its own, so this runs
// the ceremony the page's form describes (data-passkey: "register" on an invite's page, "sign-in"
// on the sign-in page; the challenge, the RP ID and, for a registration, the site's name, the
// account's user handle and name), puts the authenticator's answer into the form's hidden fields
// (base64url) and posts the form. The server checks everything; nothing here is trusted.
// The challenge lives as long as the ceremony's cookie (five minutes): a page open longer is
// renewed (a reload: a fresh challenge) before the ceremony, and says so; while the device asks
// and while the answer is checked, a line says what happens.
"use strict";
(() => {
  const form = document.querySelector("form[data-passkey]");
  if (!form) {
    return;
  }
  const start = form.querySelector("[data-passkey-start]");
  const problem = form.querySelector("[data-passkey-error]");
  const status = form.querySelector("[data-passkey-status]");
  const loaded = Date.now();
  // The challenge's life (the ceremony's cookie), the time kept for the answer's post, and the
  // least time a ceremony gets: a page older than that is renewed first.
  const CHALLENGE_MS = 300000;
  const POST_MS = 20000;
  const LEAST_MS = 90000;
  const RENEWED = "passkey-renewed";
  const say = (text) => {
    if (status) {
      status.textContent = text || "";
      status.hidden = !text;
    }
  };
  try {
    if (window.sessionStorage.getItem(RENEWED)) {
      window.sessionStorage.removeItem(RENEWED);
      say(status && status.dataset.renewed);
    }
  } catch {
    // No storage: the page is renewed all the same, without the line.
  }
  if (!window.PublicKeyCredential || !navigator.credentials) {
    problem.hidden = false;
    return;
  }
  const bytes = (text) => {
    const plain = text.replace(/-/g, "+").replace(/_/g, "/");
    const padded = plain + "=".repeat((4 - (plain.length % 4)) % 4);
    return Uint8Array.from(atob(padded), (char) => char.charCodeAt(0));
  };
  const encoded = (buffer) => {
    let binary = "";
    for (const byte of new Uint8Array(buffer)) {
      binary += String.fromCharCode(byte);
    }
    return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  };
  const set = (name, buffer) => {
    form.elements.namedItem(name).value = buffer ? encoded(buffer) : "";
  };
  const data = form.dataset;
  start.hidden = false;
  start.addEventListener("click", async () => {
    // What is left of the challenge's life, less the post: the ceremony's timeout.
    const timeout = Math.min(240000, CHALLENGE_MS - POST_MS - (Date.now() - loaded));
    if (timeout < LEAST_MS) {
      try {
        window.sessionStorage.setItem(RENEWED, "1");
      } catch {
        // See above.
      }
      window.location.reload();
      return;
    }
    start.disabled = true;
    problem.hidden = true;
    say(status && status.dataset.waiting);
    try {
      if (data.passkey === "register") {
        const made = await navigator.credentials.create({
          publicKey: {
            challenge: bytes(data.challenge),
            rp: { id: data.rpId, name: data.rpName },
            user: { id: bytes(data.userId), name: data.userName, displayName: data.userName },
            pubKeyCredParams: [
              { type: "public-key", alg: -7 },
              { type: "public-key", alg: -257 },
            ],
            authenticatorSelection: { residentKey: "required", requireResidentKey: true, userVerification: "required" },
            attestation: "none",
            timeout,
          },
        });
        set("credential", made.rawId);
        set("client_data", made.response.clientDataJSON);
        set("attestation", made.response.attestationObject);
      } else {
        const used = await navigator.credentials.get({
          publicKey: { challenge: bytes(data.challenge), rpId: data.rpId, userVerification: "required", timeout },
        });
        set("credential", used.rawId);
        set("client_data", used.response.clientDataJSON);
        set("authenticator_data", used.response.authenticatorData);
        set("signature", used.response.signature);
        set("user_handle", used.response.userHandle);
      }
      say(status && status.dataset.sending);
      form.submit();
    } catch {
      say("");
      problem.hidden = false;
      start.disabled = false;
    }
  });
})();
